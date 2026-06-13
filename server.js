const express = require('express');
const bcrypt = require('bcryptjs');
const jwt = require('jsonwebtoken');
const cors = require('cors');
const fs = require('fs');
const path = require('path');

const app = express();
const PORT = 3000;
const SECRET = 'aboudev_network_secret_2024';
const DB_FILE = path.join(__dirname, 'users.json');

app.use(cors());
app.use(express.json());

// Init DB
if (!fs.existsSync(DB_FILE)) {
  fs.writeFileSync(DB_FILE, JSON.stringify({ users: [] }));
}

const getUsers = () => JSON.parse(fs.readFileSync(DB_FILE)).users;
const saveUsers = (users) => fs.writeFileSync(DB_FILE, JSON.stringify({ users }, null, 2));

// REGISTER
app.post('/auth/register', async (req, res) => {
  try {
    const { username, email, password } = req.body;
    if (!username || !email || !password) {
      return res.status(400).json({ error: 'Tous les champs sont requis' });
    }
    const users = getUsers();
    if (users.find(u => u.email === email)) {
      return res.status(400).json({ error: 'Email déjà utilisé' });
    }
    const hashedPassword = await bcrypt.hash(password, 10);
    const newUser = {
      id: Date.now().toString(),
      username,
      email,
      password: hashedPassword,
      createdAt: new Date().toISOString()
    };
    users.push(newUser);
    saveUsers(users);
    const token = jwt.sign({ id: newUser.id, email }, SECRET, { expiresIn: '30d' });
    res.json({ token, user: { id: newUser.id, username, email } });
  } catch (err) {
    res.status(500).json({ error: 'Erreur serveur' });
  }
});

// LOGIN
app.post('/auth/login', async (req, res) => {
  try {
    const { email, password } = req.body;
    const users = getUsers();
    const user = users.find(u => u.email === email);
    if (!user) {
      return res.status(401).json({ error: 'Email ou mot de passe incorrect' });
    }
    const valid = await bcrypt.compare(password, user.password);
    if (!valid) {
      return res.status(401).json({ error: 'Email ou mot de passe incorrect' });
    }
    const token = jwt.sign({ id: user.id, email }, SECRET, { expiresIn: '30d' });
    res.json({ token, user: { id: user.id, username: user.username, email } });
  } catch (err) {
    res.status(500).json({ error: 'Erreur serveur' });
  }
});

// PROFIL
app.get('/auth/profile', (req, res) => {
  try {
    const token = req.headers.authorization?.split(' ')[1];
    if (!token) return res.status(401).json({ error: 'Token manquant' });
    const decoded = jwt.verify(token, SECRET);
    const users = getUsers();
    const user = users.find(u => u.id === decoded.id);
    if (!user) return res.status(404).json({ error: 'Utilisateur introuvable' });
    res.json({ id: user.id, username: user.username, email: user.email });
  } catch (err) {
    res.status(401).json({ error: 'Token invalide' });
  }
});

// TEST
app.get('/', (req, res) => {
  res.json({ status: 'AbouDev Network Server running', version: '1.0.0' });
});

app.listen(PORT, '0.0.0.0', () => {
  console.log(`AbouDev Network Server démarré sur port ${PORT}`);
});
