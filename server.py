import os
import psycopg2
from psycopg2.extras import RealDictCursor
from flask import Flask, request, jsonify
from flask_cors import CORS
from datetime import datetime

app = Flask(__name__)
CORS(app)

DATABASE_URL = os.environ.get('DATABASE_URL')

# ══════════════════════════════
# BASE DE DONNÉES
# ══════════════════════════════
def db():
    return psycopg2.connect(DATABASE_URL)

def init_db():
    conn = db()
    cur = conn.cursor()
    cur.execute('''
        CREATE TABLE IF NOT EXISTS utilisateurs (
            id        SERIAL PRIMARY KEY,
            nom       TEXT NOT NULL,
            telephone TEXT UNIQUE NOT NULL,
            code      TEXT,
            pts       INTEGER DEFAULT 0,
            parties   INTEGER DEFAULT 0,
            date_ins  TIMESTAMP DEFAULT NOW()
        )
    ''')
    cur.execute('''
        CREATE TABLE IF NOT EXISTS parties (
            id          SERIAL PRIMARY KEY,
            telephone   TEXT,
            nom         TEXT,
            jeu         TEXT,
            difficulte  TEXT,
            pts_gagnes  INTEGER DEFAULT 0,
            bonnes      INTEGER DEFAULT 0,
            total_q     INTEGER DEFAULT 0,
            date_partie TIMESTAMP DEFAULT NOW()
        )
    ''')
    cur.execute('''
        CREATE TABLE IF NOT EXISTS retraits (
            id          SERIAL PRIMARY KEY,
            telephone   TEXT,
            nom         TEXT,
            numero_paiement TEXT,
            montant     INTEGER,
            operateur   TEXT,
            statut      TEXT DEFAULT 'en_attente',
            date_demande TIMESTAMP DEFAULT NOW(),
            date_paiement TIMESTAMP
        )
    ''')
    conn.commit()
    cur.close()
    conn.close()
    print("✅ Base de données prête")

# ══════════════════════════════
# API ENDPOINTS
# ══════════════════════════════

@app.route('/')
def home():
    return jsonify({'statut': 'ok', 'message': 'MathWin CI Server ✅'})

# ── Inscription ──
@app.route('/api/register', methods=['POST'])
def register():
    d = request.json
    try:
        conn = db(); cur = conn.cursor()
        cur.execute('''
            INSERT INTO utilisateurs (nom, telephone, code, pts)
            VALUES (%s, %s, %s, 2000)
            ON CONFLICT (telephone) DO UPDATE SET nom = EXCLUDED.nom
        ''', (d.get('nom',''), d.get('telephone',''), d.get('code','')))
        conn.commit(); cur.close(); conn.close()
        print(f"🆕 Inscription : {d.get('nom')} | {d.get('telephone')}")
        return jsonify({'ok': True})
    except Exception as e:
        print(f"❌ {e}")
        return jsonify({'ok': False}), 500

# ── Score de partie ──
@app.route('/api/score', methods=['POST'])
def score():
    d = request.json
    try:
        conn = db(); cur = conn.cursor()
        cur.execute('''
            INSERT INTO parties (telephone, nom, jeu, difficulte, pts_gagnes, bonnes, total_q)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
        ''', (d.get('telephone'), d.get('nom'), d.get('jeu'), d.get('difficulte'),
              d.get('pts_gagnes',0), d.get('bonnes',0), d.get('total_questions',0)))
        cur.execute('''
            UPDATE utilisateurs SET pts = pts + %s, parties = parties + 1
            WHERE telephone = %s
        ''', (d.get('pts_gagnes',0), d.get('telephone')))
        conn.commit(); cur.close(); conn.close()
        print(f"🎮 Score : {d.get('nom')} | {d.get('jeu')} | +{d.get('pts_gagnes')} pts")
        return jsonify({'ok': True})
    except Exception as e:
        print(f"❌ {e}")
        return jsonify({'ok': False}), 500

# ── Demande de retrait ──
@app.route('/api/retrait', methods=['POST'])
def retrait():
    d = request.json
    tel    = d.get('telephone','')
    nom    = d.get('nom','')
    num_paiement = d.get('numero_paiement', tel)
    montant   = int(d.get('montant', 0))
    operateur = d.get('operateur', 'wave')
    pts_deduits = int(d.get('pts_deduits', 0))
    try:
        conn = db(); cur = conn.cursor()
        # Créer la demande
        cur.execute('''
            INSERT INTO retraits (telephone, nom, numero_paiement, montant, operateur, statut)
            VALUES (%s, %s, %s, %s, %s, 'en_attente')
        ''', (tel, nom, num_paiement, montant, operateur))
        # Déduire les points
        cur.execute('UPDATE utilisateurs SET pts = pts - %s WHERE telephone = %s',
                    (pts_deduits, tel))
        conn.commit(); cur.close(); conn.close()
        print(f"💰 RETRAIT DEMANDÉ : {nom} | {montant} F CFA → {operateur} {num_paiement}")
        return jsonify({'ok': True, 'message': 'Demande enregistrée'})
    except Exception as e:
        print(f"❌ {e}")
        return jsonify({'ok': False}), 500

# ── Marquer retrait comme payé ──
@app.route('/api/retrait/<int:rid>/payer', methods=['POST'])
def payer_retrait(rid):
    try:
        conn = db(); cur = conn.cursor()
        cur.execute('''
            UPDATE retraits SET statut = 'paye', date_paiement = NOW()
            WHERE id = %s
        ''', (rid,))
        conn.commit(); cur.close(); conn.close()
        print(f"✅ Retrait #{rid} marqué comme PAYÉ")
        return jsonify({'ok': True})
    except Exception as e:
        return jsonify({'ok': False}), 500

# ── Leaderboard ──
@app.route('/api/leaderboard', methods=['GET'])
def leaderboard():
    try:
        conn = db(); cur = conn.cursor(cursor_factory=RealDictCursor)
        cur.execute('SELECT nom, pts, parties FROM utilisateurs ORDER BY pts DESC LIMIT 20')
        rows = [dict(r) for r in cur.fetchall()]
        cur.close(); conn.close()
        return jsonify({'ok': True, 'joueurs': rows})
    except:
        return jsonify({'ok': True, 'joueurs': []})

# ══════════════════════════════
# ADMIN (pour le dashboard)
# ══════════════════════════════

@app.route('/admin/stats')
def admin_stats():
    try:
        conn = db(); cur = conn.cursor(cursor_factory=RealDictCursor)
        cur.execute('SELECT COUNT(*) AS n FROM utilisateurs')
        users = cur.fetchone()['n']
        cur.execute('SELECT COUNT(*) AS n FROM parties')
        parties = cur.fetchone()['n']
        cur.execute("SELECT COUNT(*) AS n FROM retraits WHERE statut='en_attente'")
        en_attente = cur.fetchone()['n']
        cur.execute("SELECT COALESCE(SUM(montant),0) AS n FROM retraits WHERE statut='paye'")
        total_paye = cur.fetchone()['n']
        cur.close(); conn.close()
        return jsonify({'utilisateurs': users, 'parties': parties,
                        'en_attente': en_attente, 'total_paye': total_paye})
    except Exception as e:
        return jsonify({'erreur': str(e)}), 500

@app.route('/admin/users')
def admin_users():
    try:
        conn = db(); cur = conn.cursor(cursor_factory=RealDictCursor)
        cur.execute('SELECT * FROM utilisateurs ORDER BY pts DESC')
        rows = [dict(r) for r in cur.fetchall()]
        cur.close(); conn.close()
        return jsonify(rows)
    except Exception as e:
        return jsonify([]), 500

@app.route('/admin/retraits')
def admin_retraits():
    try:
        conn = db(); cur = conn.cursor(cursor_factory=RealDictCursor)
        cur.execute("SELECT * FROM retraits ORDER BY date_demande DESC")
        rows = [dict(r) for r in cur.fetchall()]
        cur.close(); conn.close()
        return jsonify(rows)
    except Exception as e:
        return jsonify([]), 500

if __name__ == '__main__':
    init_db()
    port = int(os.environ.get('PORT', 5000))
    app.run(host='0.0.0.0', port=port)
