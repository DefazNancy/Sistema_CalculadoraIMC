from flask import Flask
from flask_mysqldb import MySQL
from flask_login import LoginManager
from dotenv import load_dotenv
import os

load_dotenv()  # Cargar variables desde .env

app = Flask(__name__)

# Configuración de conexión con MySQL
app.config['MYSQL_HOST'] = os.getenv('MYSQL_HOST')
app.config['MYSQL_USER'] = os.getenv('MYSQL_USER')
app.config['MYSQL_PASSWORD'] = os.getenv('MYSQL_PASSWORD')
app.config['MYSQL_DB'] = os.getenv('MYSQL_DB')

mysql = MySQL(app)

# Configuración de login
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'

# Cargador de usuario
from app.models import Usuario

@login_manager.user_loader
def load_user(user_id):
    from app.models import Usuario
    cur = mysql.connection.cursor()
    cur.execute("SELECT id, nombre, password, clasificacion FROM usuarios WHERE id = %s", (user_id,))
    result = cur.fetchone()
    cur.close()
    if result:
        return Usuario(*result)
    return None


# Importar rutas al final
from app import routes
app.secret_key = os.getenv('SECRET_KEY')

from datetime import timedelta

app.config['SESSION_PERMANENT'] = False
app.config['PERMANENT_SESSION_LIFETIME'] = timedelta(minutes=15)
