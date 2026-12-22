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
    if kind=="covertrial":
        schema=kwargs["json"]["text"]["format"]["schema"]
        assert "fillPhoto" not in schema["$defs"]["Letter"]["properties"]
        assert all(obj.get("additionalProperties")==False for obj in [schema,*schema["$defs"].values()] if obj.get("type")=="object")
    if kind=="identity":
        return fake(dict(proposals=["Halo","Triptych","Ink"],selected=1,typography="Lyrical",gesture="A contrasting diptych",references=["citizen-09"]))
    if kind=="coverdecision":
        ballot=kwargs["json"]["input"][0]["content"]
        assert sum(x["type"]=="input_image" for x in ballot)==3
        assert all("Approach" not in x.get("text","") for x in ballot)
        return fake(dict(selected=1,assessment="Second",carry="Contrast"))
    if kind in ("covertrial","issueinterior","critique"):
        def frame(name,*ids):
            return dict(name=name,reason="Optical balance",paper="#eeeeee",layers=[dict(kind="rect",x=0,y=0,w=50,h=30,color="#eeeeee",stroke=0,opacity=1,d=""),dict(kind="type",text="CHECK",face="bold",size=6,x=1,y=1,w=20,h=9,angle=0,tracking=0,color="#eeeeee",align="left",bend=0,outline=False),dict(kind="type",text="TEST",face="bold",size=12,x=8,y=10,w=38,h=24,angle=0,tracking=0,color="#000000",align="center",bend=22,outline=True)],images=[dict(kind="image",afterInk=0,source=k,x=100*i/len(ids),y=0,w=100/len(ids),h=100,focusX=50,focusY=50,shape="rect",window="M0 0 L100 0 L95 100 L0 100 Z",tone="natural",zoom=1,fade="left",feather=18,blend="normal") for i,k in enumerate(ids)])
        if kind=="covertrial":
            return fake(dict(directions=[dict(study=kwargs["json"]["text"]["format"]["schema"]["$defs"]["Direction"]["properties"]["study"]["enum"][0],idea="Approach",typography="Bold",cover=frame("First",0)) for i in range(3)]))
        if kind=="issueinterior":
            return fake(dict(concept="Cosmos",vision="Blue",back=frame("Last",1),spreads=[frame("Middle",0,1)],alternatives=[dict(index=2,canvas=frame("Other",1)),dict(index=1,canvas=frame("Second",1,0))]))
        assert len([v for v in kwargs["json"]["input"][0]["content"] if v["type"]=="input_image"])==9
        assert any('"before": 100, "after": 0' in v.get("text","") for v in kwargs["json"]["input"][0]["content"])
        return fake(dict(assessment="Bring forward",preferAlternative=[],redesigns=[dict(index=2,canvas=frame("Replacement",1))]))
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
node magazine-test.mjs
node proof-test.mjs
node storyboard-test.mjs
node exploration-test.mjs
node typography-test.mjs
node lettering-test.mjs
node editorial-test.mjs
pdftotext /tmp/atelier-selected.pdf - | grep -F Midnight
STUDIO_URL=http://127.0.0.1:5187 npm test
