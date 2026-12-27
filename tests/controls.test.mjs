import {execFile} from 'node:child_process';
import {promisify} from 'node:util';
import {test} from 'node:test';
import assert from 'node:assert/strict';

for(let size=3;size<=8;size++){
 test('DOM · '+size+' seats, references, support, separate drafts, consent after model change and exit',async()=>{
  const {stdout,stderr}=await promisify(execFile)(process.execPath,['tests/controls.mjs',String(size)],{
   timeout:30000,env:{NODE_NO_WARNINGS:'1'}
  });
  assert.equal(stderr,'');
  assert.match(stdout,/restored: true/);
  assert.match(stdout,/ended: true/);
 });
}
