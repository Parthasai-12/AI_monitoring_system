import os
from dotenv import load_dotenv
from supabase import create_client, Client

load_dotenv()

SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = os.getenv("SUPABASE_KEY")

supabase: Client = create_client(SUPABASE_URL, SUPABASE_KEY)


# ── Reports ──────────────────────────────────────────
def get_reports(limit=50, offset=0, structure_type=None, threat_level=None):
    q = supabase.table("reports").select("*").order("timestamp", desc=True)
    if structure_type and structure_type != "All":
        q = q.eq("structure_id", structure_type)
    if threat_level:
        q = q.eq("threat_level", threat_level)
    q = q.range(offset, offset + limit - 1)
    return q.execute().data


def insert_report(data: dict):
    return supabase.table("reports").insert(data).execute().data


# ── Alerts ───────────────────────────────────────────
def get_alerts(limit=100):
    return (supabase.table("alerts")
            .select("*")
            .order("timestamp", desc=True)
            .limit(limit)
            .execute().data)


def insert_alert(data: dict):
    return supabase.table("alerts").insert(data).execute().data


# ── Contacts ─────────────────────────────────────────
def get_contacts():
    return (supabase.table("contacts")
            .select("*")
            .order("name")
            .execute().data)


def upsert_contact(data: dict):
    return supabase.table("contacts").upsert(data).execute().data


def delete_contact(contact_id: str):
    return (supabase.table("contacts")
            .delete()
            .eq("id", contact_id)
            .execute().data)


# ── Settings ─────────────────────────────────────────
def get_settings():
    rows = supabase.table("settings").select("*").execute().data
    return {r["key"]: r["value"] for r in rows}


def save_setting(key: str, value: str):
    return (supabase.table("settings")
            .upsert({"key": key, "value": value}, on_conflict="key")
            .execute().data)


# ── Storage ──────────────────────────────────────────
def upload_snapshot(filename: str, file_bytes: bytes):
    """Upload danger snapshot to Supabase storage and return public URL."""
    try:
        bucket = supabase.storage.from_("snapshots")
        bucket.upload(filename, file_bytes, {"content-type": "image/jpeg"})
        return f"{SUPABASE_URL}/storage/v1/object/public/snapshots/{filename}"
    except Exception as e:
        print(f"Storage upload failed: {e}")
        return None
