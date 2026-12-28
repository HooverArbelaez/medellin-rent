import unittest, json
from unittest.mock import patch
from datetime import date, timedelta, datetime
from zoneinfo import ZoneInfo
from parse import cfg, areas, rent, extract
from monitor import update, report, group, peers, form
from run import collect, run
from sources import construcasas

D = date(2026, 12, 26)


def post(
    i=2,
    text="Casa en arriendo La Cruz $650.000 sin amoblar, 2 alcobas 1 baño, 55 m²",
    **kw
):
    return dict(Texto=text, Fuente="Aviso", Fecha=str(D), row=i, added=str(D), **kw)


class Tests(unittest.TestCase):
    def test_price(self):
        for v in ["650", "650 mil", "$650.000", "650,000"]:
            self.assertEqual(rent("arriendo " + v), 650000)
        for v in [
            "650",
            "mide 650 metros",
            "arriendo depósito 650 mil",
            "arriendo $650.000 o $850.000",
            "tel 3101234567",
        ]:
            self.assertIsNone(rent(v))

    def test_details(self):
        r = extract(
            post(
                text="Se arrienda apartamento La Cruz segundo piso canon 650 mil, sin puertas en habitaciones y baño, servicios independientes, servicios incluidos, cocina y sala en un solo espacio, balcón, patio, zona de ropas, depósito 100 mil, administración 50.000"
            )
        )
        self.assertEqual(
            [
                r[k]
                for k in [
                    "floor",
                    "rent",
                    "bedroom_doors",
                    "bathroom_door",
                    "utilities",
                    "included",
                    "layout",
                    "balcony",
                    "patio",
                    "laundry",
                    "deposit",
                    "administration",
                ]
            ],
            [
                2,
                650000,
                False,
                False,
                "independent",
                True,
                "combined",
                True,
                True,
                True,
                100000,
                50000,
            ],
        )

    def test_area(self):
        for i, g in enumerate(cfg["areas"], 1):
            for a in g:
                self.assertEqual(areas(a), [(a, i)])
        self.assertTrue(extract(post(Barrio="Santa Inés"))["review"])
        for s in [
            "Santa Cruz",
            "por días",
            "pieza",
            "venta",
            "oficina",
            "local comercial",
            "arriendo habitación",
        ]:
            self.assertIsNone(extract(post(text="arriendo apartamento " + s)))

    def test_privacy(self):
        state = {}
        update(
            state,
            form,
            [
                post(
                    text="Casa La Cruz canon 650 mil María Pérez Calle 42 # 30-22 310 123 4567",
                    Notas="Juan",
                    Enlace="https://example.org/Juan",
                    Barrio="La Cruz",
                )
            ],
            D,
        )
        for s in ["Calle", "3101234567", "Juan", "Pérez", "María", "30-22"]:
            self.assertNotIn(s, json.dumps(state, ensure_ascii=False))

    def test_duplicates(self):
        s = {}
        a = post()
        b = post(3)
        b["Fuente"] = "WhatsApp"
        update(s, form, [a, b], D)
        self.assertEqual(len(group(s["listings"], D)), 1)
        self.assertFalse(group(s["listings"], D + timedelta(days=30)))

    def test_changes(self):
        s = {}
        a = post()
        update(s, form, [a], D)
        self.assertIn("Baseline", report(s, D, [], [])[0])
        a["Texto"] = a["Texto"].replace("650", "700")
        for i in range(2):
            update(s, form, [a], D)
            body = report(s, D, [], [])[0]
            self.assertEqual("650,000 → COP 700,000" in body, not i)
        self.assertEqual(len(next(iter(s["listings"].values()))["prices"]), 2)

    def test_retire(self):
        s = {}
        update(s, construcasas, [post(_agency="Construcasas", _id="123")], D)
        with patch.object(construcasas, "collect", side_effect=ValueError()):
            self.assertIn("ERROR", collect(s, D, [construcasas])[0])
        for i in range(3):
            update(s, construcasas, [], D)
            self.assertEqual(len(group(s["listings"], D)), int(i < 2))

    def test_estimates(self):
        s = {}
        update(
            s,
            form,
            [
                post(
                    i,
                    text="Casa en arriendo La Cruz sin amoblar 2 alcobas 1 baño 55 m²",
                    Canon=600000 + i * 10000,
                )
                for i in range(2, 5)
            ],
            D,
        )
        rows = group(s["listings"], D)
        self.assertEqual(len(peers(rows, "P1", None, D)), 3)
        self.assertIn("Low confidence", report(s, D, [], [])[0])
        self.assertIn("prior n=3", report(s, D + timedelta(days=7), [], [])[0])
        for f, v in [("furnished", True), ("priority", 3), ("included", True)]:
            tmp = rows[0].copy()
            tmp[f] = v
            self.assertFalse(peers([tmp], "P1", None, D))

    def test_daily(self):
        day = str(datetime.now(ZoneInfo("America/Bogota")).date())
        with patch("run.history",return_value={"reserved":day}), patch("run.deliver") as send:
            run("scheduled")
            send.assert_not_called()

    def test_mail(self):
        from run import deliver

        with patch.dict(
            "os.environ",
            dict(
                GMAIL_USER="sender@example.org",
                GMAIL_APP_PASSWORD="dummy",
                REPORT_TO="receiver@example.org",
            ),
        ), patch("run.smtplib.SMTP_SSL") as smtp:
            deliver(str(D), "No changes", "rent")
            msg = smtp.return_value.__enter__.return_value.send_message.call_args.args[
                0
            ]
            self.assertEqual(msg["Subject"], "La Cruz rent report - 2026-12-26")
            self.assertEqual(next(msg.iter_attachments()).get_filename(), "active.csv")

    def test_form_repeat(self):
        s = {}
        a = post(text="Se arrienda casa en La Cruz canon 650 mil")
        b = dict(a, row=3, Fuente="WhatsApp")
        update(s, form, [a, b], D)
        self.assertEqual(len(group(s["listings"], D)), 1)

    def test_spanish(self):
        r = extract(
            post(
                text="Casa arriendo primer piso en La Honda dos alcobas un baño cocina separada en baldosa $650.000"
            )
        )
        self.assertEqual(
            [r[k] for k in ["bedrooms", "bathrooms", "floor", "layout", "finish"]],
            [2, 1, 1, "separate", "tile"],
        )
        self.assertIsNone(extract(post(Barrio="Santa Cruz")))

    def test_three_posts_two_runs(self):
        rows = [
            post(2),
            post(3, text="Arriendo apartamento La Honda piso 2 $780.000 con balcón"),
            post(4, text="Arriendo apartaestudio Santa Inés $850.000 sin balcón"),
        ]
        state = {}
        with patch.object(form, "collect", return_value=rows, create=True):
            first, csv = collect(state, D, [form])
            second, csv2 = collect(state, D, [form])
        self.assertEqual(csv, csv2)
        self.assertEqual(len(state["listings"]), 3)
        self.assertIn("No changes observed", second)
        self.assertEqual(len(csv.splitlines()), 4)

    def test_suspicious(self):
        self.assertTrue(
            extract(post(text="Casa arriendo La Cruz $9.000.000"))["review"]
        )

    def test_zero_alert(self):
        state = {"counts": {"Construcasas": 2}}
        with patch.object(construcasas, "collect", return_value=[]):
            self.assertIn("ALERT", collect(state, D, [construcasas])[0])
    def test_history_encryption(self):
        import os
        from run import cipher,history
        from cryptography.fernet import InvalidToken
        with patch.dict(os.environ,CRUZ_HISTORY_KEY=os.urandom(32).hex()):
            x=cipher().encrypt(b'{"test":"private data"}')
            self.assertNotIn(b'private data',x)
            with patch("run.Path.exists",return_value=True),patch("run.Path.read_bytes",return_value=x):
                self.assertEqual(history(),{'test':'private data'})
            with patch.dict(os.environ,CRUZ_HISTORY_KEY=os.urandom(32).hex()):
                self.assertRaises(InvalidToken,cipher().decrypt,x)

    def test_unkeyed_snapshot(self):
        from run import persist
        with patch('run.Path.write_bytes') as write,patch('run.Path.write_text') as stamp,patch('run.subprocess.run'):
            persist({'reserved':str(D),'private':'hidden'},False)
            write.assert_not_called()
            stamp.assert_called_once_with(str(D))

    def test_oriente_exclusion(self):
        self.assertEqual(sum(map(len,cfg['areas'])),11)
        self.assertFalse(areas('Oriente'))
        self.assertIsNone(extract(post(text='Arriendo casa barrio Oriente 650 mil')))
        self.assertIsNone(extract(post(Barrio='Oriente')))
        for name,tier in [('Bello Oriente',2),('Manrique Oriental',3)]:
            r=extract(post(text=f'Arriendo casa {name} 650 mil'))
            self.assertEqual((r['neighborhood'],r['priority']),(name,tier))

    def test_no_sheet_or_reminder(self):
        body,_=collect({},D,[])
        self.assertIn("Meta permission required",body)
        self.assertNotIn("form",body.lower())
        self.assertNotIn("sheet",body.lower())

    def test_public_index_search(self):
        from sources import facebook
        item = dict(url="https://www.facebook.com/groups/123/posts/456/?tracking=name",
                    title="Arriendo casa La Cruz Manrique", description="Tel 3101234567")
        with patch.dict("os.environ", CRUZ_BRAVE_SEARCH_KEY="dummy"), patch.object(facebook.time,"sleep"), patch.object(facebook.requests,"get") as get:
            get.return_value.status_code=200
            get.return_value.json.return_value={"web":{"results":[item,item]}}
            body="\n".join(facebook.summary())
            self.assertEqual(get.call_count,22)
            self.assertTrue(all(c.args[0]==facebook.API for c in get.call_args_list))
            self.assertEqual(body.count("/posts/456"),1)
            self.assertNotIn("tracking",body)
            self.assertNotIn("3101234567",body)
        for title in ["Arriendo casa Santa Cruz Medellín","Venta casa La Cruz Manrique","Arriendo barrio Oriente Medellín"]:
            self.assertIsNone(facebook.candidate(dict(item,title=title)))

    def test_index_failure(self):
        from sources import facebook
        with patch.dict("os.environ", CRUZ_BRAVE_SEARCH_KEY="dummy"),patch.object(facebook.requests,"get") as get:
            get.return_value.status_code=403
            self.assertIn("incomplete index", "\n".join(facebook.summary()))
            self.assertEqual(get.call_count,1)

    def test_no_key_no_request(self):
        from sources import facebook
        with patch.dict("os.environ", CRUZ_BRAVE_SEARCH_KEY=""),patch.object(facebook.requests,"get") as get:
            self.assertIn("Marketplace https", "\n".join(facebook.summary()))
            get.assert_not_called()

    def test_ordinary_facebook_posts(self):
        from sources.facebook import candidate
        for path in ('ejemplo/posts/pfbid123abc','groups/vecinos/posts/pfbid123abc',
                     'story.php?id=123&story_fbid=456','groups/123/permalink/456/'):
            hit=candidate(dict(url='https://www.facebook.com/'+path,description='Se alquila en La Cruz Manrique. Info por interno.'))
            self.assertEqual(hit[0],'La Cruz')
            self.assertNotIn('?',hit[1])
        for text in ['Busco arriendo en La Cruz Manrique','Se arrienda en Santa Cruz Medellín','Se alquila en barrio Oriente Medellín']:
            self.assertIsNone(candidate(dict(url='https://www.facebook.com/ejemplo/posts/123',description=text)))
