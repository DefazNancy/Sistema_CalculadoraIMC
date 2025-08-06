from flask_login import UserMixin

from flask_login import UserMixin

class Usuario(UserMixin):
    def __init__(self, id, nombre, password, clasificacion):
        self.id = id
        self.nombre = nombre
        self.password = password
        self.clasificacion = clasificacion  # ahora sí puede recibir el cuarto argumento
