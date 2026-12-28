from unittest import TestCase, mock
from core import *
from report import render
from sources.construcasas import parse
from tempfile import TemporaryDirectory
import os, run, send


def row(i="1", p=3000000, source="Agency"):
    return listing(
        source,
        i,
        "https://example.org/" + source + "/" + i,
        "Laureles",
        100,
        p,
        "apartamento",
        bedrooms=3,
        bathrooms=2,
    )


@mock.patch("builtins.print", new=lambda *args, **kwargs: None)
class Rent(TestCase):
    def test_price(self):
        self.assertEqual(number("$ 4.500.000"), 4500000)
        self.assertEqual(number("4.500.000,00"), 4500000)
        self.assertEqual(number("55,5 m²"), 55.5)
        self.assertEqual(
            listing("X", "1", "url", "A", 95, "$3,500,000", "")["rent"], 3500000
        )
        self.assertIsNone(number("consultar"))

    def test_bounds(self):
        self.assertEqual(
            list(map(group, [49, 50, 55, 60, 60.1, 89, 90, 500, None])),
            [None, "B", "B", "B", None, None, "A", "A", None],
        )

    def test_duplicate(self):
        a, b, c = row(), row(source="B"), row("3")
        c["url"] = a["url"]
        for x in (a, b, c):
            x["miss"] = 0
        duplicates([a, b, c])
        self.assertTrue(b["duplicate"].startswith("possible"))
        self.assertTrue(c["duplicate"].startswith("duplicate"))

    def test_history(self):
        s = {}

        def run(rows):
            return update(s, "Agency", rows, "2026-12-26")[0]

        self.assertEqual(len(run([row(), row()])), 1)
        self.assertFalse(run([row()]))
        self.assertEqual(run([row(p=2500000)])[0], ("change", "Agency:1", 3000000))
        self.assertEqual(run([row(p=3200000)])[0][-1], 2500000)
        run([row("2")])
        run([])
        run([row("2")])
        self.assertEqual(s["records"]["Agency:1"]["miss"], 2)
        self.assertEqual(run([row("2")])[0][0], "gone")

    def test_alert(self):
        s = {}
        update(s, "Agency", [row(str(i)) for i in range(5)], "2026-12-01")
        for rows in [[], [row()]]:
            self.assertIn("ALERT", update(s, "Agency", rows, "2026-12-02")[1])
        self.assertEqual(s["records"]["Agency:1"]["miss"], 0)

    def test_city(self):
        h = "<h1>Apartamento para Arriendo, Código 5</h1><table><tr><td>Código</td><td>5</td></tr><tr><td>Municipio</td><td>Bello</td></tr></table>"
        self.assertIsNone(parse(h, "5"))
        self.assertIsNone(
            listing("x", "a", "url", "L", 99, 5000000, "Alquiler por días")
        )

    def test_outlier(self):
        self.assertTrue(row(p=100)["flag"])
        self.assertIsNone(row()["total"])

    def test_trend(self):
        s = {}
        for d in ["2026-11-26", "2026-12-19", "2026-12-26"]:
            ev, _ = update(s, "Agency", [row()], d)
            html, csv = render(s, ev, [], d, ["Agency"])
        self.assertIn("30d +0.0%", html)
        self.assertIn("7d +0.0%", html)
        self.assertEqual(len(csv.splitlines()), 2)

    def test_empty_email(self):
        html, csv, ok = run.process({}, [([], "timeout"), ([], None)], "2026-12-26")
        self.assertIn("No fresh inventory", html)
        self.assertIn("ALERT zero", html)
        self.assertEqual(len(csv.splitlines()), 1)

    def test_schedule(self):
        cwd = os.getcwd()
        try:
            with TemporaryDirectory() as tmp, mock.patch(
                "sys.argv", ["run.py", "schedule"]
            ), mock.patch("run.fetch", return_value=([], None)) as fetch:
                os.chdir(tmp)
                run.main()
                Path("pending.json").replace("history.json")
                Path("day.txt").unlink()
                run.main()
                self.assertFalse(Path("day.txt").exists())
                self.assertEqual(fetch.call_count, len(run.all_sources))
        finally:
            os.chdir(cwd)

    def test_admin(self):
        a = listing(
            "A",
            "1",
            "url",
            "X",
            90,
            3000000,
            "No incluye la administración. Administración: $ 350.000",
        )
        self.assertEqual(a["total"], 3350000)
        b = listing("A", "1", "url", "X", 90, 3000000, "Administración incluida")
        self.assertEqual(b["total"], 3000000)

    def test_email(self):
        cwd = os.getcwd()
        try:
            with TemporaryDirectory() as tmp, mock.patch.dict(
                os.environ,
                GMAIL_USER="sender@example.org",
                REPORT_TO="recipient@example.org",
                GMAIL_APP_PASSWORD="mock",
            ), mock.patch("send.smtplib.SMTP_SSL") as mail, mock.patch(
                "send.subprocess.run"
            ) as git:
                os.chdir(tmp)
                Path("report.html").write_text("<p>Baseline</p>")
                Path("active.csv").write_text("source,id")
                Path("day.txt").write_text("2026-12-26")
                Path("pending.json").write_text("{}")
                mail.return_value.send_message.return_value = {}
                send.deliver()
                msg = mail.return_value.send_message.call_args.args[0]
                self.assertEqual(msg["Subject"], "Medellín rent report - 2026-12-26")
                self.assertEqual(
                    next(msg.iter_attachments()).get_filename(), "active-2026-12-26.csv"
                )
                self.assertEqual(str(msg["From"]), "sender@example.org")
            self.assertEqual(str(msg["To"]), "recipient@example.org")
        finally:
            os.chdir(cwd)

    def test_other_catalogs(self):
        from sources import catalog

        for heading, details in [
            (
                "Apartamento disponible para el arriendo Codigo: 9",
                "Medellín, Laureles $2,100,000 Área 55m 2 Habitaciones 2 Baños 1 Garajes 1",
            ),
            (
                "Apartamento en Arriendo",
                "Medellín, Laureles $2,100,000 Código 9 Destinación Arriendo Tipo Apartamento Estrato 3 Area 55 m 2 Alcobas 2 Baños 1",
            ),
        ]:
            html = (
                f"<title>Arriendo</title><h1>{heading}</h1>{details} Datos de contacto"
            )
            r = catalog.parse(html, "9", "test", "https://example.org")
            self.assertEqual(
                (r["neighborhood"], r["area"], r["rent"], r["bedrooms"]),
                ("Laureles", 55, 2100000, 2),
            )
            self.assertIsNone(
                catalog.parse(
                    html.replace("Medellín", "Envigado"),
                    "9",
                    "test",
                    "https://example.org",
                )
            )

    def test_agencies(self):
        self.assertEqual(len(run.sources), len({s.host for s in run.sources}))
        self.assertEqual(len(run.all_sources), len({s.name for s in run.all_sources}))
        self.assertTrue(all(s.host.startswith("https://") for s in run.sources))

    def test_home_redirect(self):
        from sources import catalog, tu_vivienda
        from httpclient import UnavailableListing

        sitemap = "/inmueble/4-apartamento-arriendo-medellin-a /inmueble/5-apartamento-arriendo-medellin-b"
        with mock.patch.object(catalog, "Client") as c, mock.patch.object(
            catalog, "parse", return_value=row()
        ):
            c.return_value.get.side_effect = [sitemap, UnavailableListing(), "valid"]
            self.assertEqual(len(list(tu_vivienda.collect())), 1)
            c.return_value.get.side_effect = [
                sitemap,
                UnavailableListing(),
                UnavailableListing(),
            ]
            with self.assertRaises(RuntimeError):
                list(tu_vivienda.collect())

    def test_sample_rotation(self):
        s = {}
        for i in ["1", "2", "2", "2", "2"]:
            ev, _ = update(s, "Agency", [row(i)], "2026-12-26", sampled=True)
            self.assertFalse(any(k == "gone" for k, *_ in ev))
        self.assertTrue(s["records"]["Agency:1"]["outside_sample"])
        html, csv = render(s, [], [], "2026-12-26", ["Agency"])
        self.assertEqual(len(csv.splitlines()), 2)
        ev, _ = update(s, "Agency", [row("1", 2700000)], "2026-12-27", sampled=True)
        self.assertEqual(ev, [("change", "Agency:1", 3000000)])
        self.assertFalse(s["records"]["Agency:1"].get("outside_sample"))

    def test_portal_validation(self):
        from sources.portal import make

        def prop(path, hood="Robledo"):
            return make(
                "Example", "https://example.org", 123, path, hood, "55.0", 2300000, ""
            )

        self.assertEqual(prop("/apartamento/123")["area"], 55)
        self.assertIsNone(prop("/apartamento/123", "Envigado"))
        self.assertIsNone(prop("//external.org/123"))
        self.assertIsNone(prop("/apartamento/123?phone=0"))

