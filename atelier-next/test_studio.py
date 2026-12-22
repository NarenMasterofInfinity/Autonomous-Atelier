import json
import os
import tempfile
from unittest import TestCase, mock
import httpx
from fastapi.testclient import TestClient

working = tempfile.TemporaryDirectory()
os.environ["ATELIER_HOME"] = working.name
os.environ["ATELIER_OFFLINE"] = "1"
import studio


def layer(kind):
    return dict(
        kind=kind,
        x=1,
        y=1,
        w=39,
        h=30,
        color="#332211",
        font="serif",
        size=3,
        align="left",
        opacity=1,
        label="",
    )


def fake(payload):
    return httpx.Response(
        200,
        request=httpx.Request("POST", "https://example.invalid/"),
        json={
            "output": [
                {"content": [{"type": "output_text", "text": json.dumps(payload)}]}
            ],
            "usage": {"input_tokens": 1000, "output_tokens": 1100},
        },
    )


def valid_pair():
    designs = []
    for name, paper in (("First light", "#efdfcc"), ("Midnight", "#0e1524")):
        light = name == "First light"
        ink = "#0e1524" if light else "#efdfcc"
        designs.append(
            dict(
                name=name,
                paper=paper,
                reason="Test layout",
                layers=[
                    {
                        **layer("photo"),
                        "x": 0 if light else 50,
                        "y": 0,
                        "w": 50,
                        "h": 100,
                    },
                    {
                        **layer("title"),
                        "x": 54 if light else 4,
                        "y": 9,
                        "size": 12,
                        "color": ink,
                    },
                    {
                        **layer("body"),
                        "x": 54 if light else 4,
                        "y": 51,
                        "size": 1.8,
                        "color": ink,
                    },
                    {
                        **layer("label"),
                        "x": 54 if light else 4,
                        "y": 90,
                        "h": 6,
                        "label": name,
                        "size": 1.2,
                        "color": ink,
                    },
                ],
            )
        )
    return fake({"designs": designs})


class Studio(TestCase):
    def test_photo_fade_survives_proof_and_review(self):
        from refinement import Edit, patch
        from director import Design

        photo = dict(
            layer("photo"), zoom=1, anchorX=50, anchorY=50, fade="right", feather=38
        )
        scene = Design(
            name="Portrait",
            paper="#100f15",
            reason="Side light",
            layers=[photo, layer("title")],
        )
        edit = Edit(
            spread=0,
            critique="Shift title",
            adjustments=[dict(layer=1, property="x", value=55)],
        )
        self.assertEqual(patch(scene.model_dump(), edit)["layers"][0], photo)

    def setUp(self):
        self.client = TestClient(studio.app, headers={"X-Atelier": "studio"})
        self.brief = dict(
            title="Orbit",
            text="Intro",
            photo="/sample/rocket.jpg",
            references=["citizen-09"],
        )

    @mock.patch("studio.subprocess.run")
    def test_pdf_download(self, render):
        url = "/sample/rocket.jpg"
        render.return_value.stdout = b"%PDF-test"
        response = self.client.post(
            "/api/pdf", json={"pages": [{"img": {"url": url}}], "title": "Unsaved"}
        )
        self.assertEqual(response.content, b"%PDF-test")
        self.assertEqual(response.headers["content-type"], "application/pdf")
        job = json.loads(render.call_args.kwargs["input"])
        self.assertEqual(job["snapshot"]["title"], "Unsaved")
        self.assertIn(url, job["assets"])
        for pages in [[], [dict(img=dict(url="https://example.invalid/photo"))]]:
            self.assertEqual(
                self.client.post("/api/pdf", json={"pages": pages}).status_code, 422
            )
        render.assert_called_once()

    @mock.patch("studio.gallery")
    def test_legacy_ink_proof_uses_solid_ink(self, gallery):
        text = dict(
            kind="type",
            fillPhoto=0,
            url="/sample/rocket.jpg",
            color="#000000",
            outline=True,
        )
        cover = dict(directed=True, layers=[text])
        plan = dict(feature=dict(front=cover, back=cover), spreads=[])
        response = self.client.post("/api/ink-proof", json=plan)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json()["feature"]["front"]["layers"][0],
            dict(kind="type", color="#000000", outline=False),
        )
        self.assertEqual(text["fillPhoto"], 0)

    def test_cover_history_is_geometry_only(self):
        import magazine

        photo = dict(kind="image", url="/private.jpg", x=0, y=45, w=100, h=55)
        title = dict(kind="type", text="personal", face="editorial", x=5, y=10, size=20)
        sig = magazine.composition_signature(dict(layers=[photo, title]))
        self.assertNotIn("private", json.dumps(sig))
        self.assertNotIn("personal", json.dumps(sig))
        self.assertTrue(magazine.repeats(dict(sig, photoBox=[0, 50, 100, 50]), [sig]))
        self.assertFalse(magazine.repeats(dict(sig, photoBox=[0, 0, 100, 100]), [sig]))

    def test_magazine_interior_requires_photography_and_plain_ink(self):
        import magazine

        schema = magazine.IssueInterior.model_json_schema()["$defs"]
        self.assertNotIn("fillPhoto", schema["Letter"]["properties"])
        self.assertEqual(schema["PhotoSpread"]["properties"]["images"]["minItems"], 1)
        self.assertFalse(schema["Letter"]["additionalProperties"])

    def test_competing_turns_recover_unique_source_match_only(self):
        from types import SimpleNamespace
        import magazine

        def spread(i):
            return SimpleNamespace(images=[SimpleNamespace(source=i)], layers=[])

        alt = SimpleNamespace(index=1, canvas=spread(2))
        issue = SimpleNamespace(
            front=spread(0),
            spreads=[spread(1), spread(2)],
            back=spread(3),
            alternatives=[alt],
        )
        self.assertEqual(magazine.competing_turns(issue), {2: alt.canvas})
        issue.spreads.append(spread(2))
        self.assertEqual(magazine.competing_turns(issue), {})
        alt.index = 2
        self.assertEqual(magazine.competing_turns(issue), {2: alt.canvas})

    def test_reference_shortlist_tracks_the_album_and_respects_pins(self):
        from photo_map import study_selection
        from PIL import Image
        from io import BytesIO

        def patch(v):
            buf = BytesIO()
            Image.new("RGB", (60, 42), (v, v, v)).save(buf, format="PNG")
            return buf.getvalue()

        catalog = {str(v): ("Publication", patch(v)) for v in range(0, 256, 25)}
        catalog["other"] = ("Another", patch(150))
        first = study_selection(catalog, [patch(0)], ["125"])
        last = study_selection(catalog, [patch(250)], ["125"])
        self.assertTrue({"0", "25", "125", "other"} <= set(first))
        self.assertTrue({"225", "250", "125", "other"} <= set(last))
        self.assertNotEqual(set(first), set(last))
        self.assertEqual(first, study_selection(catalog, [patch(0)], ["125"]))

    def test_composition_observations_are_advisory(self):
        import magazine

        photo = dict(
            kind="image",
            source=0,
            x=0,
            y=0,
            w=50,
            h=100,
            shape="rect",
            window="",
            zoom=1,
            blend="normal",
            fade="none",
        )
        title = dict(kind="type", x=55, y=10, w=40, h=20, size=15)
        board = dict(layers=[photo, title], observations=[])
        self.assertEqual(len(magazine.observations(board, board)), 2)
        self.assertEqual(board["observations"], [])
        title["x"] = 40
        self.assertFalse(magazine.observations(board, None))

    def test_negative_space_avoids_face_regions(self):
        from PIL import Image
        from photo_map import regions

        data = regions(Image.new("RGB", (160, 80), "#223344"), [[0, 0, 52, 100]])
        self.assertEqual(data["palette"], ["#223344"])
        self.assertTrue(data["quiet"])
        self.assertTrue(all(q[0] >= 52 for q in data["quiet"]))

    def test_contour_maps_to_the_same_cropped_photo(self):
        import magazine

        canvas = magazine.Canvas(
            name="test",
            paper="#ffffff",
            reason="geometry",
            images=[
                dict(
                    kind="image",
                    afterInk=0,
                    x=0,
                    y=0,
                    w=50,
                    h=100,
                    source=0,
                    zoom=1.5,
                    focusX=25,
                    focusY=50,
                    shape="rect",
                    window="",
                    tone="natural",
                    blend="normal",
                    fade="none",
                    feather=0,
                ),
            ],
            layers=[
                dict(kind="foreground", imageLayer=0, pointX=40, pointY=30),
            ],
        )
        args = ([dict(url="/sample/rocket.jpg")], False)
        maps = [dict(aspect=1.5, faces=[[24, 35, 50, 60]])]
        board = magazine.scene(
            canvas, *args, {(0, 40, 30): [[25, 50], [50, 60], [50, 20]]}, maps
        )
        self.assertEqual(board["layers"][1]["clip"], [[25, 50], [75, 60], [75, 20]])
        self.assertTrue(magazine.scene(canvas, *args, {}, maps)["observations"])

    @mock.patch("studio.gallery")
    @mock.patch("director.httpx.post")
    def test_complete_magazine_job(self, post, gallery):
        book = dict(
            title="Orbit",
            story="An afternoon",
            photos=[dict(url="/sample/rocket.jpg"), dict(url="/sample/astronaut.png")],
        )

        def canvas(name, *sources):
            return dict(
                name=name,
                reason="A view",
                paper="#ffffff",
                layers=[],
                images=[
                    dict(
                        kind="image",
                        afterInk=0,
                        source=i,
                        x=n * 100 / len(sources),
                        y=0,
                        w=100 / len(sources),
                        h=100,
                        focusX=50,
                        focusY=50,
                        zoom=1,
                        shape="rect",
                        window="",
                        tone="natural",
                        fade="none",
                        feather=0,
                        blend="normal",
                    )
                    for n, i in enumerate(sources)
                ],
            )

        draft = dict(
            concept="An afternoon",
            vision="Cosmic",
            front=canvas("Front", 0),
            back=canvas("Back", 1),
            spreads=[canvas("Together", 0, 1)],
            alternatives=[
                dict(index=0, canvas=canvas("Alt", 0)),
                dict(index=1, canvas=canvas("Reversed", 1, 0)),
            ],
        )
        critique = dict(
            assessment="Change front",
            preferAlternative=[1],
            redesigns=[dict(index=0, canvas=canvas("New cover", 1))],
        )
        gallery.return_value = ["a", "b", "c", "d", "e"]
        invalid = dict(draft, spreads=[canvas("Missing", 0)], back=canvas("Back", 0))
        post.side_effect = [fake(invalid), fake(draft), fake(critique)]
        version = studio.save(dict(book=book, current=0))["id"]
        with (
            mock.patch.object(studio, "KEY", "fixture"),
            mock.patch.dict(os.environ, {"ATELIER_PHOTO_PYTHON": ""}),
        ):
            r = self.client.post(
                "/api/runs/" + str(version),
                json=dict(
                    title="Orbit",
                    text="",
                    mode="book",
                    writing="create",
                    references=[],
                    print_review=True,
                ),
            )
        self.assertEqual(r.status_code, 202)
        response = self.client.get("/api/runs/" + str(version)).json()
        self.assertEqual(response["state"], "ready", response)
        result = response["result"]
        self.assertEqual(result["feature"]["front"]["name"], "New cover")
        self.assertEqual(result["spreads"][0]["photos"], [1, 0])
        self.assertEqual(
            [c["cover"] for c in gallery.call_args_list[0].args[0]],
            [True, False, True, True, False],
        )
        self.assertEqual(gallery.call_count, 2)
        self.assertEqual(len(gallery.call_args.args[0]), 1)
        self.assertEqual(result["designReview"]["changed"], [0, 1])
        self.assertEqual(result["input"], 3000)
        self.assertEqual(post.call_count, 3)

    @mock.patch("studio.subprocess.run")
    def test_download_collects_cover_and_nested_photo_assets(self, render):
        render.return_value.stdout = b"%PDF-test"

        def art(url):
            return dict(directed=True, layers=[dict(kind="image", url=url)])

        snapshot = dict(
            feature=dict(
                front=art("/sample/rocket.jpg"), back=art("/sample/astronaut.png")
            ),
            pages=[dict(scene=art("/sample/hubble_deep_field.jpg"))],
        )
        self.assertEqual(self.client.post("/api/pdf", json=snapshot).status_code, 200)
        self.assertEqual(len(json.loads(render.call_args.kwargs["input"])["assets"]), 3)
        snapshot["feature"]["front"] = art("https://example.invalid/image")
        self.assertEqual(self.client.post("/api/pdf", json=snapshot).status_code, 422)
        render.assert_called_once()

    @mock.patch("director.httpx.post")
    def test_visual_commission_references(self, post):
        import magazine

        response = dict(
            proposals=["One", "Two", "Three"],
            selected=1,
            typography="Silk",
            gesture="Arch",
            references=["other"],
        )
        catalog = {k: dict(title=k, observation="Study") for k in ["pinned", "other"]}
        post.return_value = fake(response)
        result = magazine.commission("test", [], catalog, ["pinned"])
        self.assertEqual(result["identity"]["references"], ["pinned", "other"])
        schema = post.call_args.kwargs["json"]["text"]["format"]["schema"]
        self.assertEqual(schema["properties"]["references"]["minItems"], 1)
        self.assertEqual(
            set(schema["properties"]["references"]["items"]["enum"]), set(catalog)
        )
        for unknown in [[], ["missing"]]:
            post.return_value = fake(dict(response, references=unknown))
            with self.assertRaises(studio.DesignFailure):
                magazine.commission("test", [], catalog, [])

    def test_versions(self):
        raw = studio.photo_bytes(self.brief["photo"])
        urls = [
            self.client.post("/api/assets", content=raw).json()["url"] for i in range(2)
        ]
        self.assertEqual(*urls)
        self.assertEqual(self.client.get(urls[0]).content, raw)
        data = dict(
            book=dict(title="A", photos=[dict(url=urls[0])]),
            choices={"0": {"name": "Kept"}},
        )
        result = self.client.post("/api/versions", json=data).json()
        self.assertEqual(
            self.client.get("/api/versions/" + str(result["id"])).json(), data
        )

    @mock.patch("director.httpx.post")
    def test_disabled(self, post):
        self.assertEqual(
            self.client.post("/api/design", json=self.brief).status_code, 503
        )
        post.assert_not_called()

    @mock.patch.object(studio, "KEY", "fake")
    @mock.patch("director.httpx.post")
    def test_pair(self, post):
        designs = [
            dict(
                name=name,
                reason="Intro",
                paper="#ffffff" if name == "a" else "#efeada",
                layers=[layer(k) for k in ("photo", "title", "body")],
            )
            for name in ("a", "b")
        ]
        post.return_value = fake({"designs": designs})
        result = self.client.post("/api/design", json=self.brief)
        self.assertEqual(result.json()["designs"], designs)
        self.assertAlmostEqual(result.json()["estimate"], 0.0065)
        post.assert_called_once()
        req = post.call_args.kwargs["json"]
        self.assertEqual(len(req["input"][0]["content"]), 3)
        self.assertEqual(req["model"], "gpt-6.1-terra")
        self.assertEqual(req["reasoning"]["effort"], "medium")
        self.assertEqual(req["max_output_tokens"], 3400)
        self.assertFalse(req["store"])

    @mock.patch.object(studio, "KEY", "fake")
    @mock.patch("director.httpx.post")
    def test_failure(self, post):
        post.return_value = fake({"designs": []})
        self.assertEqual(
            self.client.post("/api/design", json=self.brief).status_code, 502
        )
        self.assertEqual(
            self.client.post(
                "/api/design", json={**self.brief, "photo": "/etc/passwd"}
            ).status_code,
            422,
        )
        self.assertEqual(
            self.client.post(
                "/api/design", json=self.brief, headers={"sec-fetch-site": "cross-site"}
            ).status_code,
            403,
        )
        post.assert_called_once()

    @mock.patch.object(studio, "KEY", "fake")
    @mock.patch("director.httpx.post")
    def test_fallback_and_recovery(self, post):
        post.side_effect = [fake({"designs": []}), valid_pair()]
        v = self.client.post(
            "/api/versions",
            json={
                "book": {"title": "Orbit", "photos": []},
                "current": 0,
                "choices": {"0": {"name": "Keep"}},
            },
        ).json()["id"]
        url = f"/api/runs/{v}"
        params = {**self.brief, "allow_sol": True}
        self.assertEqual(self.client.post(url, json=params).status_code, 202)
        result = self.client.get(url).json()["result"]
        self.assertEqual(result["model"], "gpt-6.2-sol")
        self.assertEqual(
            [a["model"] for a in result["attempts"]], ["gpt-6.1-terra", "gpt-6.2-sol"]
        )
        self.assertAlmostEqual(result["estimate"], 0.0195)
        saved = self.client.get(f"/api/versions/{v}").json()
        self.assertEqual(saved["runs"]["0"], result)
        self.assertEqual(saved["choices"]["0"]["name"], "Keep")
        self.assertEqual(self.client.post(url, json=params).json()["state"], "ready")
        self.assertEqual(self.client.post(url, json=self.brief).status_code, 409)
        self.assertEqual(post.call_count, 2)

    @mock.patch.object(studio, "KEY", "fake")
    @mock.patch("director.httpx.post")
    def test_temporary_error_bounded(self, post):
        post.side_effect = [
            httpx.Response(503, headers={"retry-after": "0"}),
            fake({"designs": []}),
        ]
        result = self.client.post("/api/design", json={**self.brief, "allow_sol": True})
        self.assertEqual(result.status_code, 502)
        self.assertEqual(post.call_count, 2)
        self.assertEqual(post.call_args.kwargs["json"]["model"], "gpt-6.1-terra")

    @mock.patch.object(studio, "KEY", "fake")
    @mock.patch("director.httpx.post")
    def test_timeout_and_auth_never_replay(self, post):
        post.side_effect = [httpx.ReadTimeout("test"), httpx.Response(401)]
        for _ in range(2):
            self.assertEqual(
                self.client.post(
                    "/api/design", json={**self.brief, "allow_sol": True}
                ).status_code,
                502,
            )
        self.assertEqual(post.call_count, 2)

    @mock.patch.object(studio, "KEY", "fake")
    @mock.patch("director.httpx.post")
    def test_failure_preserves_pair(self, post):
        post.return_value = fake({"designs": []})
        snapshot = {
            "book": {"title": "Orbit", "photos": []},
            "current": 0,
            "runs": {"0": {"designs": ["saved"]}},
        }
        v = self.client.post("/api/versions", json=snapshot).json()["id"]
        self.client.post(f"/api/runs/{v}", json=self.brief)
        saved = self.client.get(f"/api/versions/{v}").json()
        self.assertEqual(saved["job"]["state"], "failed")
        self.assertEqual(saved["runs"], snapshot["runs"])
        post.assert_called_once()

    def test_paths(self):
        from director import PathLayer

        spec = dict(
            kind="path",
            x=0,
            y=0,
            w=100,
            h=100,
            stroke=0.25,
            filled=False,
            color="#dd2211",
            opacity=1,
        )
        PathLayer(**spec, d="M 0 50 C 40 80 60 20 100 50")
        for d in ("<svg/>", "M 0 1 L 4", "M 0 0 Q 2 4 5 6 Z script"):
            with self.assertRaises(ValueError):
                PathLayer(**spec, d=d)

    def test_print_editor_keeps_copy_and_checks_revisions(self):
        from finishing import finish_print

        scene = dict(
            name="Blue",
            paper="#001122",
            reason="Shadow",
            layers=[layer("title"), layer("body")],
        )
        frame = dict(text="Some words.", heading="Hello", photos=[], scene=scene)
        plan = dict(
            spreads=[frame, frame], attempts=[dict(input=10, output=15, estimate=0.01)]
        )
        ok = dict(preview="proof", issues=[], metrics=[])
        bad = dict(ok, metrics=[dict(overflow=True)])
        render = mock.Mock(side_effect=[ok, ok, ok, bad])
        changes = [dict(spread=i, scene=dict(scene, name="Revised")) for i in range(2)]
        with mock.patch(
            "director.httpx.post",
            return_value=fake(dict(assessment="Scale", changes=changes)),
        ):
            result = finish_print("fake", dict(photos=[]), plan, None, render)
        self.assertEqual(result["printReview"]["edited"], [0])
        self.assertEqual(result["spreads"][0]["text"], frame["text"])
        self.assertEqual(result["spreads"][1], frame)
        self.assertEqual(result["input"], 1010)
        self.assertEqual(scene["name"], "Blue")
        render.side_effect = OSError()
        fallback = finish_print("fake", dict(photos=[]), plan, None, render)
        self.assertEqual(fallback["spreads"], plan["spreads"])

    def test_book_theme_covers_plain_and_split_type(self):
        from theme import apply_theme, theme_from_scenes
        from pathlib import Path

        plan = json.loads(Path("src/orbit-auto.json").read_text())
        scenes = [s["scene"] for s in plan["spreads"]]
        theme = theme_from_scenes(scenes)
        self.assertEqual(theme, plan["theme"])
        for i, scene in enumerate(scenes):
            heading = next(l for l in scene["layers"] if l["kind"] == "title")
            for run in heading.get("runs", [heading]):
                run["font"] = "sans"
            revised = apply_theme(scene, theme, opening=i == 0)
            title = next(l for l in revised["layers"] if l["kind"] == "title")
            self.assertEqual(title.get("runs", [title])[0]["font"], "serif")
            self.assertEqual(heading.get("runs", [heading])[0]["font"], "sans")
            body = next(l for l in revised["layers"] if l["kind"] == "body")
            self.assertEqual([r["font"] for r in body["runs"]], ["serif", "sans"])
            self.assertEqual(apply_theme(revised, theme, opening=i == 0), revised)

    def test_themed_heading_keeps_article_with_next_line(self):
        from theme import apply_theme

        theme = dict(
            heading="serif",
            lead="serif",
            reading="sans",
            palette=["#ffeedd", "#223344"],
        )
        run = dict(take=1, turn="flat", x=5, y=20, w=29, h=10, size=4.5)
        scene = dict(
            layers=[
                dict(kind="title", runs=[run, dict(run, y=31, w=39), dict(run, y=44)])
            ]
        )

        def counts(heading):
            revised = apply_theme(scene, theme, heading=heading)
            return [r["take"] for r in revised["layers"][0]["runs"]]

        self.assertEqual(counts("The warmest seat"), [2, 1])
        self.assertEqual(counts("Warm afternoon light"), [1, 1, 1])
        self.assertEqual(counts("The"), [1, 1, 1])

    @mock.patch("director.httpx.post")
    def test_feature_proofs_use_sources_and_review(self, post):
        import feature

        book = dict(
            title="A long title preserved across the entire photographic issue",
            story="A trip.",
            photos=[dict(url="/sample/rocket.jpg"), dict(url="/sample/astronaut.png")],
        )
        beats = [
            dict(
                photo=i,
                role="opening" if i == 0 else "gathering",
                heading="Trip",
                break_after=0,
                passage="Together." if i else "",
                purpose="Set scene",
                left=20,
                right=80,
                top=21,
                bottom=63,
                photo_side="left" if i == 0 else "right",
                arc=0,
                paper="dark",
            )
            for i in range(2)
        ]
        design = dict(
            concept="Journey",
            motif="A winding path",
            shape="ribbons",
            ink="#081B3A",
            ivory="#FFF9E8",
            accent="#FFDD24",
            secondary="#087F97",
            display="poster",
            beats=beats,
        )
        post.side_effect = [
            fake(design),
            fake(
                dict(
                    assessment="Clear.",
                    selections=[
                        dict(choice="B", caption="New caption", reason="Better spacing")
                    ]
                    * 2,
                )
            ),
        ]
        read = studio.photo_bytes
        direction = feature.direct("key", book, [], read)
        render = mock.Mock(return_value=dict(preview="proof"))
        result = feature.compare("key", book, direction, read, render)
        plan = feature.select_feature(book, direction, read, result)
        self.assertEqual(render.call_count, 4)
        self.assertEqual(plan["input"], 2000)
        self.assertEqual(plan["spreads"][0]["heading"], book["title"].upper())
        self.assertEqual([s["text"] for s in plan["spreads"]], ["", "New caption"])
        self.assertEqual(direction["feature"]["beats"][1]["passage"], "Together.")
        self.assertEqual(plan["spreads"][0]["scene"]["reason"], "Better spacing")
        for shape in ("ribbons", "ripples", "rails"):
            design["shape"] = shape
            f = feature.Feature.model_validate(design)
            for i, aspect in enumerate((0.75, 1.78)):
                for variant in (0, 1):
                    scene = feature.layout(f, i, aspect, variant)
                    pic = next(l for l in scene["layers"] if l["kind"] == "photo")
                    self.assertIn("focusX", pic)
                    self.assertIn("focusY", pic)

                    self.assertNotIn("contour", pic)
            portrait = dict(marks=[], contour=[[0, 0], [100, 0], [100, 100], [0, 100]])
            for variant in (0, 1):
                scene = feature.layout(f, 1, 1.78, variant, portrait)
                self.assertEqual(
                    any("contour" in layer for layer in scene["layers"]), bool(variant)
                )

    @mock.patch("studio.supports_cutouts", return_value=True)
    @mock.patch("studio.feature_art.commission", return_value=None)
    def test_portrait_processing_requires_consent_and_review(
        self, commission, available
    ):
        brief = studio.Brief(
            title="Trip",
            text="",
            references=[],
            writing="create",
            photo_feature=True,
            print_review=True,
        )
        with (
            mock.patch("studio.feature.direct", return_value={}),
            mock.patch("studio.feature.compare", return_value=None),
            mock.patch("studio.feature.select_feature", return_value={"spreads": []}),
        ):
            studio.make_feature({}, brief)
            commission.assert_not_called()
            brief.try_cutouts = True
            brief.print_review = False
            studio.make_feature({}, brief)
            commission.assert_not_called()
            brief.print_review = True
            studio.make_feature({}, brief)
            commission.assert_called_once()

    def test_body_spacing_uses_printed_lines(self):
        from finishing import space_passage

        run = dict(turn="flat", x=5, y=30, h=18)
        scene = dict(layers=[dict(kind="body", runs=[run, dict(run, y=55)])])
        row = dict(index=0, kind="body", run=0, top=30, bottom=40)
        rows = [row, dict(row, run=1, top=55, bottom=69)]
        revised = space_passage(scene, rows)
        self.assertEqual(revised["layers"][0]["runs"][1]["y"], 42.6)
        self.assertEqual(scene["layers"][0]["runs"][1]["y"], 55)
        scene["layers"][0]["runs"][1]["x"] = 60
        self.assertIsNone(space_passage(scene, rows))

    def publication_fixture(self):
        from pathlib import Path

        data = json.loads(
            Path(__file__).with_name("src").joinpath("orbit.json").read_text()
        )
        return {k: data[k] for k in ("concept", "direction")} | {
            "theme": dict(
                heading="serif",
                lead="serif",
                reading="sans",
                palette=["#000000", "#ffffff"],
            ),
            "spreads": [
                {k: v for k, v in f.items() if k != "text"} for f in data["spreads"]
            ],
        }

    @mock.patch.object(studio, "KEY", "fake")
    @mock.patch("director.httpx.post")
    def test_complete_book(self, post):
        plan = self.publication_fixture()
        photos = [
            {"url": "/sample/" + name}
            for name in ("rocket.jpg", "astronaut.png", "hubble_deep_field.jpg")
        ]
        book = {
            "title": "Orbit",
            "story": "First.\n\nSecond.\n\nLast.",
            "photos": photos,
        }
        v = self.client.post(
            "/api/versions",
            json=dict(book=book, current=0, choices={"0": {"name": "Preserved"}}),
        ).json()["id"]
        post.return_value = fake(plan)
        url = f"/api/runs/{v}"
        req = dict(mode="book", title="Orbit", text="", references=["citizen-09"])
        self.assertEqual(self.client.post(url, json=req).status_code, 202)
        duplicate = self.client.post(url, json=req)
        self.assertEqual(duplicate.json()["state"], "ready")
        saved = self.client.get(f"/api/versions/{v}").json()
        self.assertEqual(saved["choices"]["0"]["name"], "Preserved")
        self.assertNotIn("runs", saved)
        storyboard = saved["job"]["result"]
        self.assertEqual(
            [f["text"] for f in storyboard["spreads"]], ["First.", "Second.", "Last."]
        )
        post.assert_called_once()
        outgoing = post.call_args.kwargs["json"]
        self.assertEqual(len(outgoing["input"][0]["content"]), 5)
        self.assertEqual(outgoing["model"], "gpt-6.1-terra")
        self.assertEqual(outgoing["max_output_tokens"], 10000)

    def test_storyboard_rejects_missing_sources(self):
        from publication import assemble

        for key, value in [
            ("photos", [2]),
            ("blocks", [1]),
            ("photos", []),
            ("blocks", []),
        ]:
            plan = self.publication_fixture()
            plan["spreads"][0][key] = value
            with self.assertRaises(ValueError):
                assemble(fake(plan).json(), ["A", "B", "C"], 3, "Orbit")

    def test_planning_limit_no_provider(self):
        from publication import plan_book

        with mock.patch("director.httpx.post") as post:
            with self.assertRaises(ValueError):
                plan_book(
                    "fake",
                    {"title": "Book", "story": "A" * 3700, "photos": []},
                    [],
                    None,
                )
            post.assert_not_called()

    def test_exploration_handoff(self):
        from exploration import finish_direction, fingerprint
        from pathlib import Path

        t = json.loads(Path("src/orbit-explore.json").read_text())
        book = dict(
            title="Orbit",
            story="\n\n".join(b["text"] for b in t["beats"]),
            photos=[
                dict(url="/sample/" + name)
                for name in ("rocket.jpg", "astronaut.png", "hubble_deep_field.jpg")
            ],
        )
        self.assertEqual(fingerprint(book), t["source"])
        with mock.patch("director.httpx.post") as post:
            render = mock.Mock()

            def finish():
                return finish_direction("fake", book, t, 1, None, render)

            book["photos"].reverse()
            with self.assertRaises(ValueError):
                finish()
            book["photos"].reverse()
            t["beats"][0]["text"] = "Replaced."
            with self.assertRaises(ValueError):
                finish()
            t["beats"][0]["text"] = book["story"].split("\n\n")[0]
            t["beats"].pop()
            book["story"] = book["story"].rsplit("\n\n", 1)[0]
            book["photos"].pop()
            t["source"] = fingerprint(book)
            result = finish()
            self.assertEqual(result["locked"], 2)
            self.assertEqual(
                [b["scene"] for b in result["spreads"]], t["directions"][1]["scenes"]
            )
            self.assertEqual(result["estimate"], t["estimate"])
            render.assert_not_called()
            post.assert_not_called()

    def test_visual_review_edits_only_selected_layers(self):
        from refinement import refine
        from pathlib import Path

        plan = json.loads(Path("src/orbit-winner.json").read_text())
        plan.pop("source")
        sample = json.loads(Path("src/orbit-review.json").read_text())
        edit = {
            k: sample["changes"][0][k] for k in ("spread", "critique", "adjustments")
        }
        invalid = dict(
            edit, spread=1, adjustments=[dict(layer=23, property="x", value=5)]
        )
        snapshot = dict(
            book=dict(title="Orbit", story="", photos=[dict(url="local")] * 3),
            plan=plan,
            choices={"0": dict(plan["spreads"][0]["scene"], name="My edit")},
        )
        original = json.dumps(snapshot)
        render = mock.Mock(return_value=dict(preview="proof", metrics=[], issues=[]))
        with mock.patch(
            "director.httpx.post",
            return_value=fake(
                dict(assessment="Direction holds.", edits=[invalid, edit])
            ),
        ) as post:
            result = refine("fake", snapshot, lambda url: b"photo", render)
        post.assert_called_once()
        self.assertEqual(render.call_count, 4)
        self.assertEqual(result["skipped"], 1)
        self.assertEqual(result["changes"][0]["scene"]["name"], "My edit")
        self.assertEqual(
            result["changes"][0]["scene"]["layers"],
            sample["changes"][0]["scene"]["layers"],
        )
        self.assertEqual(json.dumps(snapshot), original)
        self.assertEqual(len(post.call_args.kwargs["json"]["input"][0]["content"]), 7)

    def test_review_can_leave_book_unchanged(self):
        from refinement import refine

        data = self.publication_fixture()
        for b in data["spreads"]:
            b["text"] = "Test"
        snapshot = dict(
            book=dict(title="Orbit", story="", photos=[dict(url="local")] * 3),
            plan=data,
        )
        render = mock.Mock(return_value=dict(preview="proof", metrics=[], issues=[]))
        with mock.patch(
            "director.httpx.post",
            return_value=fake(dict(assessment="Keep it.", edits=[])),
        ):
            self.assertEqual(
                refine("fake", snapshot, lambda url: b"photo", render)["changes"], []
            )
        self.assertEqual(render.call_count, 3)

    def test_recompose_automatic_and_fixed_targets(self):
        from refinement import refine
        from director import DesignFailure
        from pathlib import Path

        data = json.loads(Path("src/orbit-winner.json").read_text())
        data.pop("source")
        book = dict(
            title="Orbit", story="", photos=[dict(url="/sample/rocket.jpg")] * 3
        )
        snapshot = dict(book=book, plan=data)
        report = json.loads(Path("src/orbit-redesign.json").read_text())
        scene = report["options"][0]["scene"]
        draft = dict(
            spread=2,
            assessment="Change the ending",
            alternatives=[scene, dict(scene, paper="#ffffff")],
        )
        render = mock.Mock(return_value=dict(preview="proof", metrics=[], issues=[]))

        def run(target):
            return refine(
                "fake",
                snapshot,
                studio.photo_bytes,
                render,
                redesign=True,
                target=target,
            )

        with mock.patch("director.httpx.post", return_value=fake(draft)) as post:
            result = run(None)
            self.assertEqual(len(result["options"]), 1)
            self.assertEqual(result["spread"], 2)
            self.assertEqual(
                len(post.call_args.kwargs["json"]["input"][0]["content"]), 13
            )
            with self.assertRaises(DesignFailure):
                run(0)
            with self.assertRaises(ValueError):
                run(4)
            self.assertEqual(post.call_count, 2)
            missing = dict(
                scene, layers=[l for l in scene["layers"] if l["kind"] != "body"]
            )
            post.return_value = fake(
                dict(draft, alternatives=[missing, data["spreads"][2]["scene"]])
            )
            with self.assertRaises(DesignFailure):
                run(2)

    def test_typeset_proofs_and_source_binding(self):
        from pathlib import Path
        from proof import normalize, local_revision
        from exploration import bind
        from director import Design

        sample = json.loads(Path("src/orbit-typography.json").read_text())["options"][0]
        scene = sample["scene"]
        self.assertEqual(normalize(scene), scene)
        self.assertEqual(
            bind(
                Design.model_validate(scene), dict(photos=[0], text="Closing passage")
            ),
            scene,
        )
        row = dict(sample["after"]["metrics"][1], overflow=True)
        before = dict(scene=scene, metrics=[row], issues=["Overflow"])
        with mock.patch(
            "proof.render",
            return_value=sample["after"] | dict(metrics=[dict(row, overflow=False)]),
        ):
            out = local_revision(
                before, "Beyond the glass", "Closing passage", None, None
            )
        runs = out["designs"][1]["layers"][row["index"]]["runs"]
        original = scene["layers"][row["index"]]["runs"]
        self.assertEqual(runs[0], original[0])
        self.assertLess(runs[1]["size"], original[1]["size"])
        original[0]["x"] = 99
        with self.assertRaises(ValueError):
            normalize(scene)

    def test_lettering_roundtrip(self):
        from pathlib import Path
        from proof import normalize

        scene = json.loads(Path("src/orbit-typography.json").read_text())["options"][0][
            "scene"
        ]
        run = scene["layers"][4]["runs"][0]
        run["art"] = dict(
            ink="photo",
            curve=13,
            width=0.95,
            drawn=False,
            cutout=[dict(x=2, y=4), dict(x=8, y=4), dict(x=2, y=8)],
        )
        self.assertEqual(normalize(scene), scene)
        run["art"]["cutout"][0]["x"] = 101
        with self.assertRaises(ValueError):
            normalize(scene)
        run["art"]["cutout"] = []
        scene["layers"][4]["kind"] = "body"
        with self.assertRaises(ValueError):
            normalize(scene)

    def test_photo_essay_and_verbatim_modes(self):
        from publication import assemble
        from exploration import parse_directions
        from pathlib import Path

        example = json.loads(Path("src/orbit-short.json").read_text())
        draft = example["trial"]
        beats = draft["beats"]
        for b in beats:
            b["blocks"] = []
        raw = fake(dict(beats=beats, directions=draft["directions"])).json()
        t = parse_directions(raw, [], 3, "Untitled", "create")
        self.assertTrue(t["beats"][2]["text"])
        self.assertEqual(t["beats"][0]["heading"], "Orbit")
        plan = example["plan"]
        for b in plan["spreads"]:
            b["blocks"] = []
        data = {k: plan[k] for k in ("spreads", "concept", "direction")}
        data["theme"] = self.publication_fixture()["theme"]
        p = assemble(fake(data).json(), [], 3, "Untitled", "create")
        self.assertEqual(p["spreads"][2]["text"], t["beats"][2]["text"])
        data["spreads"][0]["blocks"] = [0]
        p = assemble(fake(data).json(), ["Launch night."], 3, "Orbit", "polish")
        self.assertEqual(p["writing"], "polish")
        with self.assertRaises(ValueError):
            assemble(fake(data).json(), ["Launch night."], 3, "Orbit")

    def test_blind_comparison_and_continuation(self):
        from pathlib import Path
        from exploration import judge, finish_direction

        example = json.loads(Path("src/orbit-short.json").read_text())
        t = example["trial"]
        verdict = t.pop("verdict")
        data = {k: verdict[k] for k in ("observations", "reason", "selected")}
        render = mock.Mock(return_value=dict(preview="image", issues=[]))
        with mock.patch("director.httpx.post", return_value=fake(data)) as post:
            result = judge("fake", example["book"], t, studio.photo_bytes, render)
            self.assertEqual(render.call_count, 6)
            self.assertEqual(result["verdict"]["selected"], 1)
            sent = post.call_args.kwargs["json"]["input"][0]["content"]
            self.assertEqual(len(sent), 12)
            self.assertTrue(json.loads(sent[0]["text"])["photo_frames_percent"])
            self.assertNotIn("Night Suit", json.dumps(sent))
            self.assertNotIn("verdict", t)
            post.return_value = fake(
                dict(scenes=[example["plan"]["spreads"][2]["scene"]])
            )
            plan = finish_direction(
                "fake", example["book"], result, 0, studio.photo_bytes, render
            )
            self.assertEqual(plan["writing"], "create")
            sent = post.call_args.kwargs["json"]["input"][0]["content"]
            self.assertEqual(json.loads(sent[0]["text"])["editor_feedback"]["index"], 0)
            self.assertEqual(plan["spreads"][1]["text"], t["beats"][1]["text"])
