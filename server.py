from flask import Flask, request, jsonify
def verify_payment():
    data = request.json
    device_id = data.get("device_id")
    mpesa_code = data.get("mpesa_code", "").upper().strip()
    if not mpesa_code or not device_id:
        return jsonify({"verified": False, "reason": "Missing fields"})
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT device_id FROM payments WHERE mpesa_code = ? AND verified = 1", (mpesa_code,))
    existing = c.fetchone()
    if existing and existing[0] != device_id:
        conn.close()
        return jsonify({"verified": False, "reason": "Code already used"})
    c.execute("INSERT OR IGNORE INTO payments (device_id, mpesa_code, amount, verified, timestamp) VALUES (?, ?, ?, 1, ?)",
              (device_id, mpesa_code, RANSOM_AMOUNT_KES, datetime.now().isoformat()))
    c.execute("UPDATE devices SET locked = 0, paid = 1, unlocked_at = ? WHERE device_id = ?",
              (datetime.now().isoformat(), device_id))
    conn.commit()
    conn.close()
    return jsonify({"verified": True})

def check_admin_auth():
    auth = request.headers.get("Authorization", "")
    return auth == f"Bearer {ADMIN_SECRET_KEY}"

@app.route("/admin/devices", methods=["GET"])
def list_devices():
    if not check_admin_auth():
        return jsonify({"error": "Unauthorized"}), 401
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT device_id, phone_number, locked, paid, created_at FROM devices ORDER BY created_at DESC")
    rows = c.fetchall()
    conn.close()
    devices = [{"device_id": r[0], "phone": r[1], "locked": bool(r[2]), "paid": bool(r[3]), "registered": r[4]} for r in rows]
    return jsonify({"devices": devices})

@app.route("/admin/unlock/<device_id>", methods=["POST"])
def admin_unlock(device_id):
    if not check_admin_auth():
        return jsonify({"error": "Unauthorized"}), 401
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("UPDATE devices SET locked = 0, unlocked_at = ? WHERE device_id = ?",
              (datetime.now().isoformat(), device_id))
    conn.commit()
    conn.close()
    return jsonify({"status": "unlocked", "device_id": device_id})

@app.route("/admin/stats", methods=["GET"])
def stats():
    if not check_admin_auth():
        return jsonify({"error": "Unauthorized"}), 401
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT COUNT(*) FROM devices WHERE locked = 1")
    locked = c.fetchone()[0]
    c.execute("SELECT COUNT(*) FROM devices WHERE paid = 1")
    paid = c.fetchone()[0]
    c.execute("SELECT COALESCE(SUM(amount), 0) FROM payments WHERE verified = 1")
    revenue = c.fetchone()[0]
    conn.close()
    return jsonify({"locked_devices": locked, "paid_devices": paid, "total_revenue_kes": revenue})

@app.route("/download")
def download_page():
    return """<html><head><title>SecureGuard</title><meta name="viewport" content="width=device-width, initial-scale=1"></head>
    <body style="background:#1a1a2e;color:white;text-align:center;padding:60px 20px;font-family:Arial">
    <h1>🛡️ SecureGuard</h1><p style="color:#ccc">Your device needs protection.</p>
    <a href="/static/app-release.apk" style="display:inline-block;padding:18px 40px;background:#4ECDC4;color:#1a1a2e;text-decoration:none;border-radius:8px;font-weight:bold;font-size:1.2em;margin-top:30px;">⬇ Download & Install</a>
    <p style="color:#666;margin-top:40px;font-size:0.8em">Android 7.0+ required</p></body></html>"""

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port)
