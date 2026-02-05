from flask import Flask, render_template, request, redirect, url_for, session
from werkzeug.security import generate_password_hash, check_password_hash
import sqlite3

app = Flask(__name__)
app.secret_key = 'une_cle_tres_secrete' # Clé pour sécuriser les sessions/cookies

# --- CONFIGURATION ---
# Coefficients de conversion (grammes de CO2 par km)
CO2_FACTORS = {
    'avion': 250,
    'voiture': 120,
    'train': 5,
    'velo': 0
}

# --- BASE DE DONNÉES ---
def get_db():
    conn = sqlite3.connect('database.db')
    return conn

def init_db():
    with get_db() as conn:
        cursor = conn.cursor()
        # Table utilisateurs avec mot de passe haché
        cursor.execute('''CREATE TABLE IF NOT EXISTS users 
                          (id INTEGER PRIMARY KEY, email TEXT UNIQUE, password TEXT, consent INTEGER)''')
        # Table trajets liés à l'utilisateur
        cursor.execute('''CREATE TABLE IF NOT EXISTS trips 
                          (id INTEGER PRIMARY KEY, user_id INTEGER, transport TEXT, distance REAL, co2 REAL)''')
        conn.commit()

# --- ROUTES ---
@app.route('/')
def home():
    return render_template('index.html')

@app.route('/register', methods=['POST'])
def register():
    email = request.form.get('email')
    password = request.form.get('password')
    consent = 1 if request.form.get('consent') else 0
    
    if not consent:
        return "Erreur : Consentement RGPD obligatoire pour créer un compte."

    hashed_pw = generate_password_hash(password)

    try:
        with get_db() as conn:
            cursor = conn.cursor()
            cursor.execute("INSERT INTO users (email, password, consent) VALUES (?, ?, ?)", 
                           (email, hashed_pw, consent))
            conn.commit()
        return "Inscription réussie ! <a href='/'>Retour à la connexion</a>"
    except sqlite3.IntegrityError:
        return "Cet email est déjà utilisé."

@app.route('/login', methods=['POST'])
def login():
    email = request.form.get('email')
    password = request.form.get('password')

    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT id, password FROM users WHERE email = ?", (email,))
        user = cursor.fetchone()

    if user and check_password_hash(user[1], password):
        session['user_id'] = user[0] 
        return redirect(url_for('dashboard'))
    
    return "Identifiants incorrects. <a href='/'>Réessayer</a>"

@app.route('/dashboard', methods=['GET', 'POST'])
def dashboard():
    if 'user_id' not in session:
        return redirect(url_for('home'))
    
    user_id = session['user_id']
    conn = get_db()
    cursor = conn.cursor()

    if request.method == 'POST':
        transport = request.form.get('transport')
        distance = float(request.form.get('distance'))
        # Utilisation de CO2_FACTORS défini plus haut
        co2 = (distance * CO2_FACTORS.get(transport, 0)) / 1000 # Résultat en kg
        cursor.execute("INSERT INTO trips (user_id, transport, distance, co2) VALUES (?, ?, ?, ?)", 
                       (user_id, transport, distance, co2))
        conn.commit()

    # Récupération des données pour l'affichage
    cursor.execute("SELECT transport, distance, co2 FROM trips WHERE user_id = ?", (user_id,))
    trips = cursor.fetchall()
    total_co2 = sum(t[2] for t in trips)
    trees_needed = round(total_co2 / 25, 2)
    
    conn.close()
    return render_template('dashboard.html', trips=trips, total_co2=round(total_co2, 2), trees=trees_needed)

@app.route('/logout')
def logout():
    session.pop('user_id', None)
    return redirect(url_for('home'))

@app.route('/delete_account', methods=['POST'])
def delete_account():
    if 'user_id' in session:
        user_id = session['user_id']
        conn = get_db()
        cursor = conn.cursor()
        # Droit à l'oubli : suppression intégrale
        cursor.execute("DELETE FROM trips WHERE user_id = ?", (user_id,))
        cursor.execute("DELETE FROM users WHERE id = ?", (user_id,))
        conn.commit()
        conn.close()
        session.pop('user_id', None)
    return redirect(url_for('home'))

if __name__ == '__main__':
    init_db()
    app.run(debug=True)