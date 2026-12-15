"""Import Strava's official bulk export archive (.zip or activities.csv) into SQLite.

Supports free Strava accounts without needing a Strava API subscription by reading
the ``activities.csv`` file from Strava's official "Download or Delete Your Account"
archive and populating the same ``activity`` and ``bike`` tables used by ``--sync``.
"""

from __future__ import annotations

import csv
from dataclasses import dataclass
from datetime import datetime, timezone
import io
import json
from pathlib import Path
import re
import sqlite3
from typing import Any, TextIO
import zipfile

from .sync import SYNC_BATCH_SIZE, upsert_activities, upsert_gear

_STRAVA_CSV_DATE_FORMATS = (
    "%b %d, %Y, %I:%M:%S %p",   # Standard Strava bulk export: "Jan 15, 2024, 8:30:00 AM"
    "%B %d, %Y, %I:%M:%S %p",   # Full month name variant
    "%b %d, %Y, %H:%M:%S",      # 24-hour variant
    "%b %d, %Y %H:%M:%S",       # 24-hour variant without second comma
    "%d %b %Y, %H:%M:%S",       # Day-first 24-hour variant (e.g. IT/ES/FR/DE exports)
    "%d %b %Y %H:%M:%S",        # Day-first 24-hour variant without comma
    "%d %b %Y, %I:%M:%S %p",    # Day-first 12-hour variant
    "%d %b %Y %I:%M:%S %p",     # Day-first 12-hour variant without comma
    "%d.%m.%Y, %H:%M:%S",       # Numeric European dot-separated
    "%d.%m.%Y %H:%M:%S",        # Numeric European dot-separated without comma
    "%Y/%m/%d, %H:%M:%S",       # Slash-separated YYYY/MM/DD
    "%Y/%m/%d %H:%M:%S",        # Slash-separated YYYY/MM/DD without comma
    "%Y-%m-%dT%H:%M:%SZ",       # ISO-8601 UTC
    "%Y-%m-%d %H:%M:%S",        # SQLite timestamp
    "%Y-%m-%d",                 # Date only
)

_APOSTROPHE_TRANSLATION = str.maketrans({
    "\u2018": "'",
    "\u2019": "'",
    "\u02bc": "'",
    "`": "'",
})

# Canonical Strava column names -> localized header aliases across Strava's export locales
# (EN, IT, ES, FR, DE, PT, NL, PL, RU, JA, ZH-CN, ZH-TW, KO).
_COLUMN_ALIASES: dict[str, tuple[str, ...]] = {
    "activity id": (
        "activity id",
        "id attività",
        "id de actividad",
        "id de l'activité",
        "aktivitäts-id",
        "id da atividade",
        "activiteits-id",
        "id aktywności",
        "идентификатор тренировки",
        "id тренировки",
        "アクティビティid",
        "活动 id",
        "活动id",
        "活動 id",
        "活動id",
        "활동 id",
    ),
    "activity date": (
        "activity date",
        "data dell'attività",
        "fecha de la actividad",
        "date de l'activité",
        "aktivitätsdatum",
        "data da atividade",
        "activiteitsdatum",
        "data aktywności",
        "дата тренировки",
        "アクティビティの日付",
        "活动日期",
        "活動日期",
        "활동 날짜",
    ),
    "activity name": (
        "activity name",
        "nome attività",
        "nombre de la actividad",
        "nom de l'activité",
        "name der aktivität",
        "aktivitätsname",
        "nome da atividade",
        "naam activiteit",
        "activiteitsnaam",
        "nazwa aktywności",
        "название тренировки",
        "アクティビティ名",
        "活动名称",
        "活動名稱",
        "활동 이름",
    ),
    "activity type": (
        "activity type",
        "tipo attività",
        "tipo de actividad",
        "type d'activité",
        "aktivitätsart",
        "tipo de atividade",
        "activiteitstype",
        "rodzaj aktywności",
        "тип тренировки",
        "アクティビティタイプ",
        "活动类型",
        "活動類型",
        "활동 유형",
    ),
    "elapsed time": (
        "elapsed time",
        "tempo trascorso",
        "tiempo transcurrido",
        "temps écoulé",
        "verstrichene zeit",
        "tempo decorrido",
        "verstreken tijd",
        "upływający czas",
        "общее время",
        "経過時間",
        "经过时间",
        "經過時間",
        "경과 시간",
    ),
    "moving time": (
        "moving time",
        "tempo in movimento",
        "tiempo en movimiento",
        "durée de déplacement",
        "temps de déplacement",
        "bewegungszeit",
        "tempo em movimento",
        "beweegtijd",
        "czas ruchu",
        "время в движении",
        "移動時間",
        "移动时间",
        "移動時間",
        "이동 시간",
    ),
    "distance": (
        "distance",
        "distanza",
        "distancia",
        "distanz",
        "distância",
        "afstand",
        "dystans",
        "дистанция",
        "расстояние",
        "距離",
        "距离",
        "거리",
    ),
    "distance.1": (
        "distance.1",
        "distanza.1",
        "distancia.1",
        "distanz.1",
        "distância.1",
        "afstand.1",
        "dystans.1",
    ),
    "elevation gain": (
        "elevation gain",
        "dislivello positivo",
        "desnivel positivo",
        "dénivelé positif",
        "höhenzunahme",
        "höhenmeter",
        "ganho de elevação",
        "hoogteverschil",
        "hoogtewinst",
        "wzrost wysokości",
        "набор высоты",
        "獲得標高",
        "海拔增益",
        "海拔高度增加",
        "고도 상승",
    ),
    "commute": (
        "commute",
        "tragitto pendolare",
        "desplazamiento",
        "déplacement",
        "trajet domicile-travail",
        "pendeln",
        "deslocamento",
        "woon-werkverkeer",
        "dojazd",
        "поездка на работу",
        "通勤",
        "통근",
    ),
    "trainer": (
        "trainer",
        "rulli",
        "rodillo",
        "entrenador",
        "home-trainer",
        "heimtrainer",
        "rolo de treino",
    ),
    "filename": (
        "filename",
        "nome del file",
        "nombre de archivo",
        "nom du fichier",
        "dateiname",
        "nome do arquivo",
        "bestandsnaam",
        "nazwa pliku",
        "имя файла",
        "ファイル名",
        "文件名",
        "檔案名稱",
        "파일 이름",
    ),
    "upload id": (
        "upload id",
    ),
    "activity gear": (
        "activity gear",
        "attrezzatura attività",
        "material de la actividad",
        "equipamiento de la actividad",
        "équipement de l'activité",
        "aktivitätsausrüstung",
        "equipamento da atividade",
        "uitrusting van activiteit",
        "sprzęt do aktywności",
        "снаряжение для тренировки",
        "アクティビティのギア",
        "活动装备",
        "活動裝備",
        "활동 장비",
    ),
    "bike": (
        "bike",
        "bicicletta",
        "bicicleta",
        "vélo",
        "rad",
        "fahrrad",
        "fiets",
        "rower",
        "велосипед",
        "バイク",
        "自行车",
        "自行車",
        "자전거",
    ),
    "gear": (
        "gear",
        "attrezzatura",
        "material",
        "equipamiento",
        "équipement",
        "ausrüstung",
        "equipamento",
        "uitrusting",
        "sprzęt",
        "снаряжение",
        "ギア",
        "装备",
        "裝備",
        "장비",
    ),
}

_HEADER_ALIAS_TO_CANONICAL: dict[str, str] = {
    alias: canonical
    for canonical, aliases in _COLUMN_ALIASES.items()
    for alias in aliases
}

# Fixed column positions in Strava's official bulk export `activities.csv` across all locales,
# used as a structural fallback if an export uses a locale not listed in _COLUMN_ALIASES.
_OFFICIAL_STRAVA_POSITIONS: dict[str, tuple[int, ...]] = {
    "activity id": (0,),
    "activity date": (1,),
    "activity name": (2,),
    "activity type": (3,),
    "elapsed time": (5, 15),
    "distance": (6, 17),
    "commute": (9, 50),
    "activity gear": (11,),
    "filename": (12,),
    "moving time": (16,),
    "elevation gain": (20,),
    "bike": (68,),
    "gear": (69,),
}

_LOCALIZED_MONTHS: dict[str, str] = {
    # January
    "jan": "Jan", "gen": "Jan", "gennaio": "Jan",
    "ene": "Jan", "enero": "Jan",
    "janv": "Jan", "janvier": "Jan",
    "januar": "Jan", "janeiro": "Jan", "januari": "Jan",
    "sty": "Jan", "styczeń": "Jan", "styczen": "Jan",
    "янв": "Jan", "января": "Jan",
    # February
    "feb": "Feb", "febbraio": "Feb", "febrero": "Feb",
    "févr": "Feb", "fevr": "Feb", "fév": "Feb", "fev": "Feb", "février": "Feb", "fevrier": "Feb",
    "februar": "Feb", "fevereiro": "Feb", "februari": "Feb",
    "lut": "Feb", "luty": "Feb", "lutego": "Feb",
    "фев": "Feb", "февраля": "Feb",
    # March
    "mar": "Mar", "marzo": "Mar", "mars": "Mar",
    "mär": "Mar", "märz": "Mar", "marz": "Mar",
    "março": "Mar", "marco": "Mar",
    "mrt": "Mar", "maart": "Mar",
    "marzec": "Mar", "marca": "Mar",
    "мар": "Mar", "марта": "Mar",
    # April
    "apr": "Apr", "aprile": "Apr", "abr": "Apr", "abril": "Apr",
    "avr": "Apr", "avril": "Apr",
    "kwi": "Apr", "kwiecień": "Apr", "kwiecien": "Apr", "kwietnia": "Apr",
    "апр": "Apr", "апреля": "Apr",
    # May
    "may": "May", "mag": "May", "maggio": "May",
    "mayo": "May", "mai": "May", "maio": "May", "mei": "May",
    "maj": "May", "maja": "May",
    "май": "May", "мая": "May",
    # June
    "jun": "Jun", "giu": "Jun", "giugno": "Jun",
    "junio": "Jun", "juin": "Jun", "juni": "Jun", "junho": "Jun",
    "cze": "Jun", "czerwiec": "Jun", "czerwca": "Jun",
    "июн": "Jun", "июня": "Jun",
    # July
    "jul": "Jul", "lug": "Jul", "luglio": "Jul",
    "julio": "Jul", "juil": "Jul", "juill": "Jul", "juillet": "Jul",
    "juli": "Jul", "julho": "Jul",
    "lip": "Jul", "lipiec": "Jul", "lipca": "Jul",
    "июл": "Jul", "июля": "Jul",
    # August
    "aug": "Aug", "ago": "Aug", "agosto": "Aug",
    "août": "Aug", "aout": "Aug",
    "sie": "Aug", "sierpień": "Aug", "sierpien": "Aug", "sierpnia": "Aug",
    "авг": "Aug", "августа": "Aug",
    # September
    "sep": "Sep", "set": "Sep", "settembre": "Sep", "setembro": "Sep",
    "sept": "Sep", "septiembre": "Sep", "septembre": "Sep",
    "wrz": "Sep", "wrzesień": "Sep", "wrzesien": "Sep", "września": "Sep",
    "сен": "Sep", "сент": "Sep", "сентября": "Sep",
    # October
    "oct": "Oct", "ott": "Oct", "ottobre": "Oct",
    "octubre": "Oct", "octobre": "Oct",
    "okt": "Oct", "oktober": "Oct",
    "out": "Oct", "outubro": "Oct",
    "paź": "Oct", "paz": "Oct", "październik": "Oct", "pazdziernik": "Oct", "października": "Oct",
    "окт": "Oct", "октября": "Oct",
    # November
    "nov": "Nov", "novembre": "Nov", "noviembre": "Nov", "novembro": "Nov",
    "lis": "Nov", "listopad": "Nov", "listopada": "Nov",
    "ноя": "Nov", "ноября": "Nov",
    # December
    "dec": "Dec", "dic": "Dec", "dicembre": "Dec", "diciembre": "Dec",
    "déc": "Dec", "décembre": "Dec", "decembre": "Dec",
    "dez": "Dec", "dezember": "Dec", "dezembro": "Dec",
    "gru": "Dec", "grudzień": "Dec", "grudzien": "Dec", "grudnia": "Dec",
    "дек": "Dec", "декабря": "Dec",
}

_MONTH_TOKEN_RE = re.compile(r"([^\W\d_]+)\.?", re.UNICODE)
_CJK_DATE_RE = re.compile(
    r"^\s*(\d{4})\s*[年년]\s*(\d{1,2})\s*[月월]\s*(\d{1,2})\s*[日일][,\s]*"
    r"(?:(\d{1,2}):(\d{2})(?::(\d{2}))?)?\s*$"
)
_AM_PM_RE = re.compile(r"\b([ap])\.?\s*m\.?(?=\s|$|,)", re.IGNORECASE)
_DAY_DOT_RE = re.compile(r"(^|\s)(\d{1,2})\.(?=\s+[^\W\d_])", re.UNICODE)
_CONNECTOR_DE_RE = re.compile(r"\s+de\s+", re.IGNORECASE)
_CONNECTOR_FR_A_RE = re.compile(r"\s+à\s+", re.IGNORECASE)

_TRUE_VALUES = {"true", "1", "1.0", "yes", "vero", "sì", "si", "oui", "ja", "sim", "tak", "да"}
_FALSE_VALUES = {"false", "0", "0.0", "no", "falso", "non", "nein", "não", "nao", "nee", "nie", "нет"}


class StravaImportError(Exception):
    """Raised when a Strava export ZIP or CSV file cannot be parsed."""


@dataclass
class ImportResult:
    """Summary of a completed Strava CSV/ZIP import."""

    activities_imported: int = 0
    gear_imported: int = 0
    rows_skipped: int = 0


def _normalize_header(raw_name: str) -> str:
    """Normalize a CSV header name for locale-resilient lookup."""
    normalized = raw_name.translate(_APOSTROPHE_TRANSLATION)
    return " ".join(normalized.strip().lower().split())


def _matches_official_strava_layout(headers: list[str]) -> bool:
    """Return True if headers match Strava's fixed official bulk export column layout.

    Across all languages, Strava's official ``activities.csv`` exports duplicate
    Elapsed Time at indices 5 & 15 and duplicate Distance at indices 6 & 17.
    """
    if len(headers) < 21:
        return False
    elapsed_a = _normalize_header(headers[5])
    elapsed_b = _normalize_header(headers[15])
    dist_a = _normalize_header(headers[6])
    dist_b = _normalize_header(headers[17])
    return bool(elapsed_a and dist_a and elapsed_a == elapsed_b and dist_a == dist_b and elapsed_a != dist_a)


def _build_header_index(headers: list[str]) -> dict[str, list[int]]:
    """Map canonical/normalized header names to all column indices (handles localized & duplicate headers)."""
    index: dict[str, list[int]] = {}
    for col_idx, raw_name in enumerate(headers):
        norm = _normalize_header(raw_name)
        if not norm:
            continue
        canonical = _HEADER_ALIAS_TO_CANONICAL.get(norm, norm)
        index.setdefault(canonical, []).append(col_idx)

    if "activity id" not in index and _matches_official_strava_layout(headers):
        for canonical, positions in _OFFICIAL_STRAVA_POSITIONS.items():
            if canonical == "commute":
                valid = [9]
                if len(headers) > 50 and _normalize_header(headers[9]) == _normalize_header(headers[50]):
                    valid.append(50)
                index.setdefault(canonical, []).extend(valid)
            else:
                valid = [pos for pos in positions if pos < len(headers)]
                if valid:
                    index.setdefault(canonical, []).extend(valid)

    return index


def _get_cell(row: list[str], index: dict[str, list[int]], header: str, *, prefer_last: bool = False) -> str:
    """Return the stripped cell value for ``header``, searching first-to-last or last-to-first."""
    positions = index.get(header.lower())
    if not positions:
        return ""
    ordered = reversed(positions) if prefer_last else positions
    for pos in ordered:
        if pos < len(row):
            val = row[pos].strip()
            if val:
                return val
    return ""


def _parse_float(raw: str) -> float | None:
    """Parse a numeric string, tolerating US/European thousands and decimal separators."""
    text = raw.strip()
    if not text:
        return None
    if "," in text and "." in text:
        if text.rfind(",") > text.rfind("."):
            # European format: "1.234,56" -> "1234.56"
            text = text.replace(".", "").replace(",", ".")
        else:
            # US/UK format: "1,234.56" -> "1234.56"
            text = text.replace(",", "")
    elif "," in text and len(text.split(",")[-1]) <= 2:
        text = text.replace(",", ".")
    else:
        text = text.replace(",", "")
    try:
        return float(text)
    except ValueError:
        return None


def _parse_duration_seconds(raw: str) -> int | None:
    """Parse duration in numeric seconds or 'HH:MM:SS' / 'MM:SS' format."""
    text = raw.strip()
    if not text:
        return None
    if ":" in text:
        parts = text.split(":")
        try:
            nums = [int(float(p)) for p in parts]
        except ValueError:
            return None
        if len(nums) == 3:
            return nums[0] * 3600 + nums[1] * 60 + nums[2]
        if len(nums) == 2:
            return nums[0] * 60 + nums[1]
        return None
    val = _parse_float(text)
    return int(round(val)) if val is not None else None


def _parse_bool(raw: str) -> bool | None:
    """Parse a Strava CSV boolean ('true'/'false'/'1'/'0'/'1.0'/'0.0')."""
    text = raw.strip().lower()
    if not text:
        return None
    if text in _TRUE_VALUES:
        return True
    if text in _FALSE_VALUES:
        return False
    return None


def _normalize_localized_date(text: str) -> str:
    """Translate localized month names and date connectors into English for strptime."""
    cleaned = _CONNECTOR_FR_A_RE.sub(", ", text)
    cleaned = _CONNECTOR_DE_RE.sub(" ", cleaned)
    cleaned = _DAY_DOT_RE.sub(r"\1\2", cleaned)
    cleaned = _AM_PM_RE.sub(lambda m: f"{m.group(1).upper()}M", cleaned)

    def _replace_month(match: re.Match[str]) -> str:
        token = match.group(1)
        mapped = _LOCALIZED_MONTHS.get(token.lower())
        return mapped if mapped is not None else match.group(0)

    cleaned = _MONTH_TOKEN_RE.sub(_replace_month, cleaned)
    return " ".join(cleaned.split())


def _parse_export_date(raw: str) -> str | None:
    """Parse a Strava export Activity Date string into UTC ISO-8601 'YYYY-MM-DDTHH:MM:SSZ'."""
    text = raw.strip()
    if not text:
        return None

    normalized = text[:-1] + "+00:00" if text.endswith("Z") else text
    try:
        dt = datetime.fromisoformat(normalized)
        if dt.tzinfo is not None:
            dt = dt.astimezone(timezone.utc)
        return dt.strftime("%Y-%m-%dT%H:%M:%SZ")
    except ValueError:
        pass

    cjk_match = _CJK_DATE_RE.match(text)
    if cjk_match:
        year, month, day = int(cjk_match.group(1)), int(cjk_match.group(2)), int(cjk_match.group(3))
        hour = int(cjk_match.group(4) or 0)
        minute = int(cjk_match.group(5) or 0)
        second = int(cjk_match.group(6) or 0)
        try:
            dt = datetime(year, month, day, hour, minute, second)
            return dt.strftime("%Y-%m-%dT%H:%M:%SZ")
        except ValueError:
            pass

    for candidate in (text, _normalize_localized_date(text)):
        for fmt in _STRAVA_CSV_DATE_FORMATS:
            try:
                dt = datetime.strptime(candidate, fmt)
                return dt.strftime("%Y-%m-%dT%H:%M:%SZ")
            except ValueError:
                continue

    return text


def _extract_distance_meters(row: list[str], index: dict[str, list[int]]) -> float | None:
    """Extract distance in meters, handling Strava's duplicate km + meters Distance columns.

    Strava's official bulk export includes two columns both named 'Distance':
    the first is formatted in kilometers (summary column) and the second is raw
    meters. When two 'Distance' columns (or 'Distance.1') are present, prefer the
    second column as meters and fall back to multiplying the first column by 1000.
    """
    if "distance.1" in index:
        meters = _parse_float(_get_cell(row, index, "distance.1"))
        if meters is not None:
            return meters

    positions = index.get("distance", [])
    if len(positions) >= 2:
        raw_meters = row[positions[-1]].strip() if positions[-1] < len(row) else ""
        meters = _parse_float(raw_meters)
        if meters is not None:
            return meters
        raw_km = row[positions[0]].strip() if positions[0] < len(row) else ""
        km = _parse_float(raw_km)
        return km * 1000.0 if km is not None else None

    if len(positions) == 1:
        raw_val = row[positions[0]].strip() if positions[0] < len(row) else ""
        return _parse_float(raw_val)

    return None


def _parse_csv_row(
    row: list[str],
    headers: list[str],
    index: dict[str, list[int]],
) -> tuple[dict[str, Any] | None, dict[str, Any] | None]:
    """Parse one CSV row into (activity_row, optional_gear_row)."""
    raw_id = _get_cell(row, index, "activity id")
    if not raw_id:
        return None, None
    try:
        activity_id = int(float(raw_id))
    except ValueError:
        return None, None

    name = _get_cell(row, index, "activity name") or None
    activity_type = _get_cell(row, index, "activity type") or None
    start_date = _parse_export_date(_get_cell(row, index, "activity date"))
    # Prefer the later raw numeric 'Elapsed Time' column when Strava includes duplicates.
    elapsed_time = _parse_duration_seconds(_get_cell(row, index, "elapsed time", prefer_last=True))
    moving_time = _parse_duration_seconds(_get_cell(row, index, "moving time"))
    distance = _extract_distance_meters(row, index)
    elevation = _parse_float(_get_cell(row, index, "elevation gain"))
    commute = _parse_bool(_get_cell(row, index, "commute", prefer_last=True))
    trainer = _parse_bool(_get_cell(row, index, "trainer"))
    filename = _get_cell(row, index, "filename")
    upload_id = _get_cell(row, index, "upload id") or None

    gear_name = _get_cell(row, index, "activity gear") or None
    bike_col = _get_cell(row, index, "bike") or None
    gear_col = _get_cell(row, index, "gear") or None
    gear_id: str | None = None
    gear_row: dict[str, Any] | None = None

    if gear_name or bike_col or gear_col:
        # Use explicit bike column as ID when distinct, otherwise derive a stable ID from gear name.
        display_name = gear_name or bike_col or gear_col
        gear_id = bike_col if bike_col and bike_col != gear_name else f"gear:{display_name}"
        gear_row = {
            "id": gear_id,
            "name": display_name,
            "json": json.dumps({"id": gear_id, "name": display_name, "source": "strava_export"}),
        }

    # Build a lossless dict snapshot of non-empty CSV fields for the raw json column.
    raw_snapshot = {
        headers[i].strip(): row[i].strip()
        for i in range(min(len(headers), len(row)))
        if headers[i].strip() and row[i].strip()
    }

    activity_row = {
        "id": activity_id,
        "upload_id": upload_id,
        "name": name,
        "start_date": start_date,
        "moving_time": moving_time,
        "elapsed_time": elapsed_time,
        "distance": distance,
        "total_elevation_gain": elevation,
        "gear_id": gear_id,
        "type": activity_type,
        "sport_type": activity_type,
        "commute": commute,
        "trainer": trainer,
        "has_location_data": bool(filename),
        "json": json.dumps(raw_snapshot),
    }
    return activity_row, gear_row


def _import_csv_stream(
    stream: TextIO,
    conn: sqlite3.Connection,
    *,
    batch_size: int = SYNC_BATCH_SIZE,
) -> ImportResult:
    """Read rows from an activities.csv text stream and upsert them into SQLite."""
    reader = csv.reader(stream)
    try:
        headers = next(reader)
    except StopIteration as e:
        raise StravaImportError("The activities.csv file is empty.") from e

    index = _build_header_index(headers)
    if "activity id" not in index:
        raise StravaImportError(
            "Invalid Strava CSV: missing required 'Activity ID' column. "
            "Expected Strava's official 'activities.csv' export."
        )

    result = ImportResult()
    activity_batch: list[dict[str, Any]] = []
    seen_gear: dict[str, dict[str, Any]] = {}

    for row in reader:
        if not any(cell.strip() for cell in row):
            continue
        activity_row, gear_row = _parse_csv_row(row, headers, index)
        if activity_row is None:
            result.rows_skipped += 1
            continue

        activity_batch.append(activity_row)
        if gear_row is not None:
            seen_gear[gear_row["id"]] = gear_row

        if len(activity_batch) >= batch_size:
            result.activities_imported += upsert_activities(conn, activity_batch)
            activity_batch.clear()

    if activity_batch:
        result.activities_imported += upsert_activities(conn, activity_batch)

    if seen_gear:
        result.gear_imported = upsert_gear(conn, seen_gear.values())

    return result


def _find_activities_csv_in_zip(archive: zipfile.ZipFile) -> str:
    """Locate activities.csv inside a Strava export ZIP archive."""
    for member in archive.namelist():
        if member.endswith("/"):
            continue
        if Path(member).name.lower() == "activities.csv":
            return member
    raise StravaImportError(
        "Could not find 'activities.csv' inside the ZIP archive. "
        "Ensure you selected the archive from Strava (Settings -> My Account -> Download or Delete Your Account)."
    )


def import_strava_export(
    export_path: str | Path,
    conn: sqlite3.Connection,
    *,
    batch_size: int = SYNC_BATCH_SIZE,
) -> ImportResult:
    """Import activities and gear from a Strava export .zip archive, extracted directory, or activities.csv."""
    path = Path(export_path).expanduser().resolve()
    if not path.exists():
        raise StravaImportError(f"Export file does not exist: {path}")
    if path.is_dir():
        candidate = path / "activities.csv"
        if not candidate.is_file():
            raise StravaImportError(
                f"Could not find 'activities.csv' inside directory: {path}"
            )
        path = candidate
    elif not path.is_file():
        raise StravaImportError(f"Export path is not a file: {path}")

    if path.suffix.lower() == ".zip" or zipfile.is_zipfile(path):
        try:
            with zipfile.ZipFile(path, "r") as archive:
                csv_member = _find_activities_csv_in_zip(archive)
                with archive.open(csv_member, "r") as raw_bytes:
                    text_stream = io.TextIOWrapper(raw_bytes, encoding="utf-8-sig", newline="")
                    return _import_csv_stream(text_stream, conn, batch_size=batch_size)
        except zipfile.BadZipFile as e:
            raise StravaImportError(f"Corrupt or invalid ZIP archive '{path}': {e}") from e

    try:
        with open(path, "r", encoding="utf-8-sig", newline="") as text_stream:
            return _import_csv_stream(text_stream, conn, batch_size=batch_size)
    except OSError as e:
        raise StravaImportError(f"Failed to read CSV file '{path}': {e}") from e
