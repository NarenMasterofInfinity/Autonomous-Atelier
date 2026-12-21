#!/usr/bin/env bash
set -eu
cd "$(dirname "$0")"
python3 -m unittest test_studio -v
python3 - <<'PY' &
import time
from unittest.mock import patch
import uvicorn
from test_studio import studio,valid_pair,fake
from fastapi.responses import Response
studio.KEY="test-fixture"
def stub(*args,**kwargs):
    kind=kwargs["json"]["text"]["format"]["name"]
    if kind in ("writtenexploration","verdict"):
        import json
        trial=json.load(open("src/orbit-short.json"))["trial"]
        if kind=="writtenexploration":
            return fake({k:trial[k] for k in ("beats","directions")})
        return fake({k:trial["verdict"][k] for k in ("reason","observations","selected")})
    if kind=="composition":
        import json
        content=kwargs["json"]["input"][0]["content"]
        assert json.loads(content[0]["text"])["target"]==2
        assert len(content)==9
        example=json.load(open("src/orbit-redesign.json"))
        return fake(dict(spread=2,assessment=example["assessment"],alternatives=[o["scene"] for o in example["options"]]))
    if kind=="artreview":
        content=kwargs["json"]["input"][0]["content"]
        assert len(content)==7 and all(im["type"]=="input_image" for im in content[2::2])
        return fake(dict(assessment="Open up the title.",edits=[dict(spread=0,critique="Give the title a little more air.",adjustments=[dict(layer=0,property="opacity",value=0.91)])]))
    if kind=="exploration":
        import json
        trial=json.load(open('src/orbit-explore.json'))
        assert json.loads(kwargs["json"]["input"][0]["content"][0]["text"])["creative_preference"]=="Test print"
        return fake(dict(beats=[{k:v for k,v in b.items() if k!="text"} for b in trial["beats"]],directions=trial["directions"]))
    if kind=="continuation":
        import json
        content=kwargs["json"]["input"][0]["content"]
        assert len(content)==4 and len(json.loads(content[0]["text"])["remaining"])==1
        assert all(im["image_url"].startswith("data:image/jpeg;base64,") for im in content[-2:])
        return fake(dict(scenes=[json.load(open('src/orbit-winner.json'))["spreads"][-1]["scene"]]))
    if kind=="printedit":
        return fake(dict(assessment="Keep this sequence.",changes=[]))
    if kind=="storyboard":
        from test_studio import Studio
        return fake(Studio().publication_fixture())
    if "revision" in kwargs["json"]["text"]["format"]["schema"]["properties"]:
        import json,base64,io
        from PIL import Image
        content=kwargs["json"]["input"][0]["content"]
        assert Image.open(io.BytesIO(base64.b64decode(content[-1]["image_url"].split(",")[1]))).size==(1500,1000)
        source=json.loads(content[-2]["text"])["current"]
        source["name"]="Revised orbit"
        source["layers"][5]["size"]=1.97
        return fake({"critique":"The body is small relative to the headline.","revision":source})
    if kwargs["json"]["model"]=="gpt-6.1-terra":
        time.sleep(2)
        return fake({"designs":[]})
    return valid_pair()
@studio.app.middleware("http")
async def fixture(request,call_next):
    if request.url.path=="/fixture-only":return Response(status_code=204)
    return await call_next(request)
with patch('director.httpx.post',stub):
    uvicorn.run(studio.app,host="127.0.0.1",port=5187,log_level="warning")
PY
pid=$!
trap 'kill "$pid" 2>/dev/null || true' EXIT
sleep 1
kill -0 "$pid"
node generation-test.mjs
node proof-test.mjs
node storyboard-test.mjs
node exploration-test.mjs
node typography-test.mjs
node lettering-test.mjs
node editorial-test.mjs
pdftotext /tmp/atelier-selected.pdf - | grep -F Midnight
STUDIO_URL=http://127.0.0.1:5187 npm test
