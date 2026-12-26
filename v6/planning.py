"""Offline realisation of reviewed, document-bound propositions.

A host can register a private semantic index, never a transcript or prompts.
This module has no access to provider credentials, model calls, or saved sessions.
It proposes speech only. Judgments, vetoes and permission checks stay upstream.
"""
from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
import json
import re
from .briefing import lens
from .schema import IDS


@dataclass(frozen=True)
class Proposition:
    key: str
    p: int
    quote: str
    subject: str
    predicate: str
    terms: tuple[str,...]

    @property
    def clause(self):
        return self.subject + self.predicate

    @property
    def link(self):
        return dict(p=self.p,quote=self.quote)


@dataclass(frozen=True)
class Choice:
    topic: str
    name: str
    relations: dict[str, Proposition]


@dataclass(frozen=True)
class Speech:
    by: str
    item: Choice
    act: str
    refs: tuple[Proposition,...]
    sentence: str
    test: str

    def prompt(self, topic=None, phase='discussion'):
        return dict(speaker=self.by, topic=topic or self.item.topic,
                    text=self.sentence, phase=phase,
                    refs=list(dict.fromkeys(i.p for i in self.refs)),
                    basis=[i.link for i in self.refs],
                    reason=f'{self.item.name} · {self.test}', hint=self.test)


def fingerprint(pages):
    # Page order and extracted text matter in addition to the file hash.
    payload=[(p['p'],p['text'].strip(),p['kind'],p.get('tables') or []) for p in pages]
    return sha256(json.dumps(payload,ensure_ascii=False,sort_keys=True).encode()).digest()


@dataclass(frozen=True)
class Index:
    signature: bytes
    choices: tuple[Choice,...]

    @classmethod
    def compile(cls,pages,atoms,groups):
        body={p['p']:p['text'] for p in pages if p['kind']=='text'}
        catalog={}
        for key,p,quote,subject,predicate,terms in atoms:
            if (key in catalog or len(quote)<4 or len(quote)>120 or quote not in body.get(int(p),'')
                    or not subject or not predicate or re.search(r'[？?。！]|[你我]们',subject+predicate)):
                raise ValueError(f'Invalid or ungrounded expression: {key}')
            catalog[key]=Proposition(key,int(p),quote,subject,predicate,tuple(terms.split()))
        result=[]
        for topic,name,edges in groups:
            rel={}
            if topic not in IDS or re.search('[？?]',name):
                raise ValueError('Unexpected management object')
            for field in edges.split():
                label,ref=field.split('=')
                if label in rel:
                    raise ValueError('Ambiguous semantic role')
                rel[label]=catalog[ref]
            result.append(Choice(topic,name,rel))
        return cls(fingerprint(pages),tuple(result))


_registry={}
_realisers={}


def register(document,atoms,groups,realise):
    """In-process owner setup only. Web requests cannot install a profile."""
    if not callable(realise):raise ValueError('No local speech function')
    _registry[document['deckSeal']]=Index.compile(document['pages'],atoms,groups)
    _realisers[document['deckSeal']]=realise


def lookup(ctx):
    book=_registry.get(ctx.get('deckSeal'))
    if book and ctx.get('purpose')=='planning' and fingerprint(ctx['pages'])==book.signature:
        return book
    return None


def plan(ctx,positions,topic,mode):
    """Optional trusted host extension, run only in the offline planning path.

    Independently verify *locations*, speaker eligibility, agenda and output form.
    Matching excerpts do not prove that a conclusion is correct.
    """
    from copy import deepcopy
    if not lookup(ctx) or ctx.get('engine',{}).get('provider')!='demo':
        return None
    speak=_realisers[ctx['deckSeal']]
    # A local proposer cannot update any scores, permissions or history.
    allowed=('goal','purpose','board','turns','answer','prompt','discussion','pages',
             'topics','deckSeal','respondingTo','manual','activePage','intent')
    safe=deepcopy({k:ctx[k] for k in allowed if k in ctx})
    result=speak(safe,deepcopy(positions),topic,mode)
    if not result:return None
    who=next((p for p in ctx['board']['people'] if p['id']==result['speaker']),None)
    if not who or result['topic'] not in ctx['discussion'] or who['powers'][result['topic']]=='inform':
        return None
    basis=result['basis']
    pages={row['p']:row['text'] for row in ctx['pages'] if row['kind']=='text'}
    if not (1<=len(basis)<=6 and 1<=len(result['refs'])<=3):return None
    if result['refs']!=list(dict.fromkeys(i['p'] for i in basis)):return None
    if not all(4<=len(i['quote'])<=120 and i['quote'] in pages.get(i['p'],'') for i in basis):
        return None
    if result['phase'] not in ('discussion','wrap') or not result['text'].strip():return None
    return {'recordOnly':result.get('recordOnly') is True, **{key:result[key] for key in ('topic','phase','text','refs','basis','speaker','hint','reason')}}
