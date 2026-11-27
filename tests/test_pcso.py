"""PCSO website parser tests (offline, against pages with the PCSO results structure)."""
import io
from datetime import date

import pytest

from omniscience.ingestion.pcso import (PCSOAccessError, PCSOClient, PCSOStructureError, chunked_ranges,
                                        parse_page, parse_results_html)

MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
          "November", "December"]


def _select(name, options):
    return f'<select name="{name}">' + "".join(f'<option value="{v}">{t}</option>' for v, t in options) + "</select>"


SEARCH_FORM = (
    '<html><head><title>PCSO Lotto Results</title></head><body><form method="post" action="./SearchLottoResult.aspx">'
    '<input type="hidden" name="__VIEWSTATE" value="vs123" />'
    '<input type="hidden" name="__VIEWSTATEGENERATOR" value="gen" />'
    '<input type="hidden" name="__EVENTVALIDATION" value="ev456" />'
    + _select("ctl00$ctl00$cphContainer$cpContent$ddlStartMonth", [(m, m) for m in MONTHS])
    + _select("ctl00$ctl00$cphContainer$cpContent$ddlStartDate", [(str(d), str(d)) for d in range(1, 32)])
    + _select("ctl00$ctl00$cphContainer$cpContent$ddlStartYear", [(str(y), str(y)) for y in range(2007, 2027)])
    + _select("ctl00$ctl00$cphContainer$cpContent$ddlEndMonth", [(m, m) for m in MONTHS])
    + _select("ctl00$ctl00$cphContainer$cpContent$ddlEndDay", [(str(d), str(d)) for d in range(1, 32)])
    + _select("ctl00$ctl00$cphContainer$cpContent$ddlEndYear", [(str(y), str(y)) for y in range(2007, 2027)])
    + _select("ctl00$ctl00$cphContainer$cpContent$ddlSelectGame",
              [("0", "All Games"), ("18", "Ultra Lotto 6/58"), ("17", "Grand Lotto 6/55")])
    + '<input type="submit" name="ctl00$ctl00$cphContainer$cpContent$btnSearch" value="Search Lotto" />'
)

RESULTS_TABLE = """
<table id="cphContainer_cpContent_GridView1">
<tr><th>LOTTO GAME</th><th>COMBINATIONS</th><th>DRAW DATE</th><th>JACKPOT (PHP)</th><th>WINNERS</th></tr>
<tr><td>Ultra Lotto 6/58</td><td>08-45-23-56-15-34</td><td>11/25/2025</td><td>49,500,000.00</td><td>0</td></tr>
<tr><td>Grand Lotto 6/55</td><td>01-02-03-04-05-06</td><td>11/24/2025</td><td>29,700,000.00</td><td>0</td></tr>
<tr><td>Ultra Lotto 6/58</td><td>01-02-03-04-05-58</td><td>11/23/2025</td><td>49,000,000.00</td><td>1</td></tr>
</table>"""


def results_page():
    return SEARCH_FORM + RESULTS_TABLE + "</form></body></html>"


def test_parse_results_filters_game_and_keeps_draw_order():
    recs, diag = parse_results_html(results_page(), "https://www.pcso.gov.ph/SearchLottoResult.aspx")
    assert diag["matched_rows"] == 2 and diag["rows_in_table"] == 3
    assert recs.loc[0, "numbers"] == [8, 45, 23, 56, 15, 34]     # draw order preserved
    assert recs.loc[0, "key"] == "2025-11-25"
    assert recs.loc[0, "jackpot"] == "49,500,000.00"
    assert recs.loc[0, "source_url"].startswith("https://www.pcso.gov.ph")
    assert set(recs["game"]) == {"Ultra Lotto 6/58"}


def test_structure_change_detected():
    html = SEARCH_FORM + "<table><tr><th>Foo</th><th>Bar</th></tr><tr><td>1</td><td>2</td></tr></table>"
    with pytest.raises(PCSOStructureError):
        parse_results_html(html, "u")


def test_form_builder_selects_dates_and_game():
    client = PCSOClient(snapshot_dir=None)
    form = client.build_form(parse_page(SEARCH_FORM), date(2015, 2, 1), date(2025, 11, 25))
    assert form["__VIEWSTATE"] == "vs123" and form["__EVENTVALIDATION"] == "ev456"
    assert form["ctl00$ctl00$cphContainer$cpContent$ddlStartMonth"] == "February"
    assert form["ctl00$ctl00$cphContainer$cpContent$ddlStartYear"] == "2015"
    assert form["ctl00$ctl00$cphContainer$cpContent$ddlEndDay"] == "25"
    assert form["ctl00$ctl00$cphContainer$cpContent$ddlSelectGame"] == "18"
    assert form["ctl00$ctl00$cphContainer$cpContent$btnSearch"] == "Search Lotto"


def test_form_missing_viewstate_is_structure_error():
    with pytest.raises(PCSOStructureError):
        PCSOClient().build_form(parse_page(SEARCH_FORM.replace("__VIEWSTATE\"", "__XX\"")), date(2020, 1, 1),
                                date(2020, 2, 1))


class _Resp(io.BytesIO):
    class _H:
        @staticmethod
        def get_content_charset():
            return "utf-8"
    headers = _H()

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


class FakeOpener:
    def __init__(self, pages):
        self.pages = list(pages)
        self.requests = []

    def open(self, req, timeout=None):
        self.requests.append(req)
        return _Resp(self.pages.pop(0).encode())


def test_client_search_roundtrip(tmp_path):
    opener = FakeOpener([SEARCH_FORM + "</form>", results_page()])
    client = PCSOClient(snapshot_dir=tmp_path, opener=opener)
    recs, diag = client.search(date(2025, 11, 1), date(2025, 11, 30))
    assert len(recs) == 2
    assert opener.requests[1].data is not None            # second call is the POST
    assert len(list(tmp_path.glob("pcso_*.html"))) == 2   # raw pages snapshotted


def test_client_http_error_is_access_error():
    import urllib.error

    class Denied:
        def open(self, req, timeout=None):
            raise urllib.error.HTTPError(req.full_url, 403, "Forbidden", {}, None)

    with pytest.raises(PCSOAccessError):
        PCSOClient(opener=Denied()).search(date(2025, 1, 1), date(2025, 1, 31))


def test_chunked_ranges_cover_period():
    ch = chunked_ranges(date(2015, 3, 10), date(2017, 6, 1))
    assert ch[0] == (date(2015, 3, 10), date(2015, 12, 31))
    assert ch[-1] == (date(2017, 1, 1), date(2017, 6, 1))
    assert len(ch) == 3
