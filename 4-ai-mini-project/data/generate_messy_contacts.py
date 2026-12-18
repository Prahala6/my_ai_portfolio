"""Generate the synthetic messy_contacts.csv (no real personal data). Seeded => reproducible.

Run:  python data/generate_messy_contacts.py
"""
import csv
import random
from pathlib import Path

random.seed(42)

FIRST = ["Aarav", "Ananya", "Karthik", "Priya", "Rahul", "Divya", "Suresh", "Meena", "Vikram", "Lakshmi",
         "Arjun", "Sneha", "Naveen", "Kavya", "Manoj", "Deepa", "Harish", "Nithya", "Gokul", "Swathi"]
LAST = ["Kumar", "Sharma", "Iyer", "Reddy", "Nair", "Menon", "Patel", "Singh", "Das", "Rao",
        "Krishnan", "Gupta", "Joshi", "Pillai", "Verma"]
CITIES = {
    "Chennai": ["Chennai", "chennai", "CHENNAI", "Chenai", "Chennnai", "Madras"],
    "Bengaluru": ["Bengaluru", "Bangalore", "bangalore", "Bengalooru", "Banglore"],
    "Mumbai": ["Mumbai", "mumbai", "Bombay", "Mumbay"],
    "Hyderabad": ["Hyderabad", "hyderabad", "Hyderbad", "Hydrabad"],
    "Delhi": ["Delhi", "delhi", "New Delhi", "Dilli"],
    "Pune": ["Pune", "pune", "Poona"],
}
DOMAINS = ["gmail.com", "yahoo.com", "outlook.com", "example.org"]


def messy_name(n):
    mode = random.choice(["ok", "lower", "upper", "spaces", "ok"])
    if mode == "lower":
        return n.lower()
    if mode == "upper":
        return n.upper()
    if mode == "spaces":
        return "  " + n.replace(" ", "   ") + " "
    return n


def messy_phone(d):
    fmt = random.choice(range(7))
    a, b = d[:5], d[5:]
    return [f"{d}", f"+91 {a} {b}", f"+91-{a}-{b}", f"0{d}", f"({a}) {b}", f"{a}-{b}", f"91{d}"][fmt]


def messy_date(y, m, d):
    import datetime as dt
    x = dt.date(y, m, d)
    fmt = random.choice(range(5))
    return [x.strftime("%Y-%m-%d"), x.strftime("%d/%m/%Y"), x.strftime("%d-%m-%Y"),
            x.strftime("%d %b %Y"), x.strftime("%b %d, %Y")][fmt]


rows = []
for i in range(1, 116):
    name = f"{random.choice(FIRST)} {random.choice(LAST)}"
    digits = random.choice("6789") + "".join(random.choice("0123456789") for _ in range(9))
    email = f"{name.lower().replace(' ', '.')}{random.randint(1, 99)}@{random.choice(DOMAINS)}"
    r = random.random()
    if r < 0.08:
        email = email.replace("@", "")          # invalid: no @
    elif r < 0.14:
        email = email.split("@")[0] + "@gmail"   # invalid: no TLD
    elif r < 0.20:
        email = email.upper()                    # valid but untidy
    city_std = random.choice(list(CITIES))
    city = random.choice(CITIES[city_std])
    row = {
        "record_id": f"R{i:04d}",
        "full_name": messy_name(name),
        "phone": messy_phone(digits),
        "email": email,
        "city": city,
        "signup_date": messy_date(random.randint(2021, 2025), random.randint(1, 12), random.randint(1, 28)),
    }
    # sprinkle missing values
    for col in ("phone", "email", "city", "signup_date"):
        if random.random() < 0.04:
            row[col] = random.choice(["", "N/A", " "])
    rows.append(row)

# Edge case: two records that differ ONLY in letter case
base = dict(rows[10])
rows.append({**base, "record_id": "R0116", "full_name": base["full_name"].upper(),
             "email": base["email"].upper()})
# Edge case: exact-content duplicates with a new id (format identical)
for k, rid in ((20, "R0117"), (35, "R0118"), (50, "R0119")):
    rows.append({**rows[k], "record_id": rid})
# one more case-only duplicate pair with lower-casing
b2 = dict(rows[60])
rows.append({**b2, "record_id": "R0120", "full_name": b2["full_name"].lower()})

random.shuffle(rows)
out = Path(__file__).parent / "messy_contacts.csv"
with open(out, "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=["record_id", "full_name", "phone", "email", "city", "signup_date"])
    w.writeheader()
    w.writerows(rows)
print(f"wrote {len(rows)} rows -> {out}")
