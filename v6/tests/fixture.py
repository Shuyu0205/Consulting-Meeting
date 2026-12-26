"""Recheck the two public, synthetic PPTX fixtures with CONTRA's local renderer.

Run from the source root with python3 -B v6/tests/fixture.py.
No API keys, server, network or real customer inputs are needed.
"""
import base64
import hashlib
import io
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch
import xml.etree.ElementTree as ET
from zipfile import ZipFile

from PIL import Image

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from v6.examples import build
from v6.engine import visible

MAIN, OTHER = "sharing", "procurement"

# Keep these strings independent from the engine. They must be present on the
# numbered *rendered* pages, not just somewhere in the PowerPoint archive.
EXAMPLE = [
    ('财务共享一期决策方案', '本次只审议验证范围，暂不签约。'),
    ('海川制造拟在南京中心试核标准采购应付。', '望岚商贸只核对账样本，暂不移交。'),
    ('通过一个完整月结的验证后，才讨论扩大范围。', '争议付款留在工厂'),
    ('已入账业务只核对原凭证。', '仅获授权的新增事项可由南京中心预制凭证。'),
    ('120万元尚未获批，不含长期运维费用。', '最多减少60万元', '系统改造40万元、试运行支持20万元'),
    ('6人是试排方案，尚未核定编制。', '月末临时支援计入总工时。'),
    ('属地保留关账和纳税申报', '南京中心跟踪未清项，属地决定是否调账。'),
    ('人效提升30%是远期测算', '首年不承诺人效提升30%。', '基期1300小时，远期1000小时。', '借调只计一次'),
    ('年净收益需扣除新增运维和过渡支出。', '没有实际减少的工资支出，不能计入现金节约。'),
    ('扩大范围、正式移交和采购签约分别报批。', '未获授权不交账，未获采购批准不签约。')
]
UPLOAD = [
    ('榆阶康养拟试点耗材集中对账', '南澈院区只提供成套耗材的差异样本。'),
    ('共享组可核对数量和单价，但没有验收或扣款决定权。',),
    ('门户年费报价18万元，采购申请尚未提交。', '不能拆分整套耗材的折让。'),
    ('合计工时从56小时降到44小时，其中院区补证多用4小时。', '现金节省按零计。'),
    ('本次仅审议对账试点，门户签约和扩大范围另行报批。', '先申请延长验证，不扩围。')
]


def check_links(archive):
    for path in archive.namelist():
        assert not path.endswith('.bin'), path
        if path.endswith('.rels'):
            assert all(rel.get('TargetMode') != 'External'
                       for rel in ET.fromstring(archive.read(path))), path
        if path.endswith('.xlsx'):
            with ZipFile(io.BytesIO(archive.read(path))) as inner:
                check_links(inner)


def inspect(path, required):
    data = build(path)
    print(path, 'sha256', hashlib.sha256(data).hexdigest())
    with ZipFile(io.BytesIO(data)) as archive:
        check_links(archive)
        size = ET.fromstring(archive.read('ppt/presentation.xml')).find('{*}sldSz')
        assert int(size.get('cx')) * 9 == int(size.get('cy')) * 16
        if path == MAIN:
            charts = sorted(p for p in archive.namelist() if '/charts/chart' in p and p.endswith('.xml'))
            values = [[int(v.text) for v in ET.fromstring(archive.read(p)).findall(
                './/{*}val/{*}numRef/{*}numCache/{*}pt/{*}v')] for p in charts]
            assert values == [[60, 40, 20], [1300, 1000]], values
            assert sum(values[0]) == 120
            assert values[1][0] * 100 == values[1][1] * 130
            assert values[1][1] == 800 + 140 + 60
    with tempfile.TemporaryDirectory() as work, patch.object(visible, 'TMP', Path(work)):
        pages, images = visible.load(data)
    assert len(pages) == len(images) == len(required)
    for n, (page, url, quotes) in enumerate(zip(pages, images, required), 1):
        assert page['p'] == n and page['kind'] == 'text' and not page['excluded'], page
        assert '虚构案例' in page['text'], n
        for quote in quotes:
            assert quote in page['text'], (path, n, quote)
        with Image.open(io.BytesIO(base64.b64decode(url.split(',')[1]))) as slide:
            assert slide.width >= 740 and abs(slide.height - slide.width * 9 / 16) <= 1
            slide.verify()
    print(f'  {len(pages)} slides, {sum(map(len, required))} page-bound text checks passed')


if __name__ == '__main__':
    inspect(MAIN, EXAMPLE)
    inspect(OTHER, UPLOAD)
