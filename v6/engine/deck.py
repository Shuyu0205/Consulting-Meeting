"""Optional offline OCR with system Tesseract language data."""
import io, os, re, subprocess
from PIL import Image, ImageOps


def render_env():
    # Renderer subprocesses do not need API keys or provider settings.
    keys = ("HOME", "PATH", "TMPDIR", "LANG", "LC_ALL", "LD_LIBRARY_PATH", "FONTCONFIG_FILE",
            "XDG_CACHE_HOME", "TESSDATA_PREFIX", "SAL_USE_VCLPLUGIN", "PYTHONPATH")
    return {key: os.environ[key] for key in keys if key in os.environ}


Image.MAX_IMAGE_PIXELS=24000000

def clean(s):
    return re.sub(r'\s+', ' ',str(s)).strip()
def ocr(blob):
    try:
        im=Image.open(io.BytesIO(blob))
        if im.width*im.height>24000000 or im.width<330 or im.height<180:return ''
        im.thumbnail((2250,1850)); buf=io.BytesIO()
        ImageOps.grayscale(im).save(buf,format='PNG')
        v=subprocess.run(['tesseract','stdin','stdout','-l','chi_sim+eng','--psm','11'],input=buf.getvalue(),stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,env={**render_env(),'OMP_THREAD_LIMIT':'1'},timeout=13)
        return re.sub(r'(?<=[\u4e00-\u9fff]) (?=[\u4e00-\u9fff])','',clean(v.stdout.decode('utf-8')))
    except Exception: return ''
