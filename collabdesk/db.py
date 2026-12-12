"""SQLite storage layer. Zero dependencies; one file you own and can back up."""
import os
import sqlite3
from datetime import date

SCHEMA = """
CREATE TABLE IF NOT EXISTS profile(
  id INTEGER PRIMARY KEY CHECK(id=1), name TEXT, handle TEXT, platform TEXT,
  niche TEXT DEFAULT 'general', followers INTEGER DEFAULT 0,
  avg_views INTEGER DEFAULT 0, engagement_rate REAL DEFAULT 0,
  email TEXT, upi_id TEXT, gstin TEXT, city TEXT, bio TEXT);
CREATE TABLE IF NOT EXISTS brands(
  id INTEGER PRIMARY KEY, name TEXT NOT NULL, contact TEXT, email TEXT,
  website TEXT, notes TEXT, created TEXT DEFAULT (date('now')));
CREATE TABLE IF NOT EXISTS deals(
  id INTEGER PRIMARY KEY, brand_id INTEGER REFERENCES brands(id),
  title TEXT NOT NULL, stage TEXT DEFAULT 'inbound', amount INTEGER DEFAULT 0,
  currency TEXT DEFAULT 'INR', deadline TEXT, notes TEXT,
  created TEXT DEFAULT (date('now')), updated TEXT DEFAULT (date('now')));
CREATE TABLE IF NOT EXISTS deliverables(
  id INTEGER PRIMARY KEY, deal_id INTEGER REFERENCES deals(id),
  kind TEXT, description TEXT, due TEXT, status TEXT DEFAULT 'pending',
  link TEXT);
CREATE TABLE IF NOT EXISTS invoices(
  id INTEGER PRIMARY KEY, deal_id INTEGER REFERENCES deals(id),
  number TEXT UNIQUE, amount INTEGER, gst_rate REAL DEFAULT 18,
  status TEXT DEFAULT 'sent', issued TEXT DEFAULT (date('now')),
  due TEXT, paid_on TEXT);
CREATE TABLE IF NOT EXISTS notes(
  id INTEGER PRIMARY KEY, deal_id INTEGER REFERENCES deals(id),
  body TEXT, created TEXT DEFAULT (date('now')));
"""
STAGES = ("inbound", "negotiating", "agreed", "in_production",
          "delivered", "invoiced", "paid", "lost")


def default_path():
    return os.environ.get("COLLABDESK_DB",
                          os.path.expanduser("~/.collabdesk/collabdesk.db"))


class DB:
    def __init__(self, path=None):
        self.path = path or default_path()
        if self.path != ":memory:":
            os.makedirs(os.path.dirname(os.path.abspath(self.path)), exist_ok=True)
        self.conn = sqlite3.connect(self.path)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys=ON")
        self.conn.execute("PRAGMA journal_mode=WAL")
        self.conn.executescript(SCHEMA)

    def close(self):
        self.conn.close()

    def q(self, sql, args=()):
        return [dict(r) for r in self.conn.execute(sql, args)]

    def one(self, sql, args=()):
        r = self.conn.execute(sql, args).fetchone()
        return dict(r) if r else None

    def run(self, sql, args=()):
        cur = self.conn.execute(sql, args)
        self.conn.commit()
        return cur.lastrowid

    # -- profile ---------------------------------------------------------
    def set_profile(self, **kw):
        cols = [c for c in kw if c in
                ("name handle platform niche followers avg_views engagement_rate "
                 "email upi_id gstin city bio").split()]
        if self.one("SELECT id FROM profile WHERE id=1"):
            sets = ",".join(f"{c}=?" for c in cols)
            self.run(f"UPDATE profile SET {sets} WHERE id=1",
                     [kw[c] for c in cols])
        else:
            self.run(f"INSERT INTO profile(id,{','.join(cols)}) "
                     f"VALUES(1,{','.join('?'*len(cols))})", [kw[c] for c in cols])
        return self.profile()

    def profile(self):
        return self.one("SELECT * FROM profile WHERE id=1") or {}

    # -- brands / deals ----------------------------------------------------
    def add_brand(self, name, contact="", email="", website="", notes=""):
        return self.run("INSERT INTO brands(name,contact,email,website,notes) "
                        "VALUES(?,?,?,?,?)", (name, contact, email, website, notes))

    def brands(self):
        return self.q("SELECT * FROM brands ORDER BY name")

    def add_deal(self, brand_id, title, amount=0, stage="inbound",
                 deadline=None, notes=""):
        if stage not in STAGES:
            raise ValueError(f"stage must be one of {STAGES}")
        return self.run("INSERT INTO deals(brand_id,title,amount,stage,deadline,notes) "
                        "VALUES(?,?,?,?,?,?)",
                        (brand_id, title, amount, stage, deadline, notes))

    def deals(self, stage=None):
        sql = ("SELECT d.*, b.name AS brand FROM deals d "
               "LEFT JOIN brands b ON b.id=d.brand_id")
        if stage:
            return self.q(sql + " WHERE d.stage=? ORDER BY d.deadline", (stage,))
        return self.q(sql + " ORDER BY d.created DESC")

    def deal(self, deal_id):
        return self.one("SELECT d.*, b.name AS brand, b.email AS brand_email "
                        "FROM deals d LEFT JOIN brands b ON b.id=d.brand_id "
                        "WHERE d.id=?", (deal_id,))

    def move_deal(self, deal_id, stage):
        if stage not in STAGES:
            raise ValueError(f"stage must be one of {STAGES}")
        self.run("UPDATE deals SET stage=?, updated=date('now') WHERE id=?",
                 (stage, deal_id))

    def add_note(self, deal_id, body):
        return self.run("INSERT INTO notes(deal_id,body) VALUES(?,?)",
                        (deal_id, body))

    # -- deliverables --------------------------------------------------------
    def add_deliverable(self, deal_id, kind, description="", due=None):
        return self.run("INSERT INTO deliverables(deal_id,kind,description,due) "
                        "VALUES(?,?,?,?)", (deal_id, kind, description, due))

    def deliverables(self, deal_id=None):
        if deal_id:
            return self.q("SELECT * FROM deliverables WHERE deal_id=? ORDER BY due",
                          (deal_id,))
        return self.q("SELECT dv.*, d.title AS deal FROM deliverables dv "
                      "LEFT JOIN deals d ON d.id=dv.deal_id ORDER BY dv.due")

    def complete_deliverable(self, dv_id, link=""):
        self.run("UPDATE deliverables SET status='done', link=? WHERE id=?",
                 (link, dv_id))

    # -- invoices -------------------------------------------------------------
    def create_invoice(self, deal_id, amount=None, gst_rate=18, due=None):
        deal = self.deal(deal_id)
        if not deal:
            raise ValueError(f"no deal {deal_id}")
        amount = deal["amount"] if amount is None else amount
        n = self.one("SELECT COUNT(*) c FROM invoices")["c"] + 1
        number = f"INV-{date.today():%Y}-{n:04d}"
        iid = self.run("INSERT INTO invoices(deal_id,number,amount,gst_rate,due) "
                       "VALUES(?,?,?,?,?)", (deal_id, number, amount, gst_rate, due))
        self.move_deal(deal_id, "invoiced")
        return self.one("SELECT * FROM invoices WHERE id=?", (iid,))

    def invoices(self):
        return self.q("SELECT i.*, d.title AS deal, b.name AS brand FROM invoices i "
                      "LEFT JOIN deals d ON d.id=i.deal_id "
                      "LEFT JOIN brands b ON b.id=d.brand_id ORDER BY i.id DESC")

    def mark_paid(self, invoice_id):
        inv = self.one("SELECT * FROM invoices WHERE id=?", (invoice_id,))
        if not inv:
            raise ValueError(f"no invoice {invoice_id}")
        self.run("UPDATE invoices SET status='paid', paid_on=date('now') WHERE id=?",
                 (invoice_id,))
        self.move_deal(inv["deal_id"], "paid")
