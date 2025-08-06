from app import app, mysql
from flask import render_template, request, redirect, url_for
from flask import request, redirect, url_for, render_template, flash
from flask_login import login_user
from werkzeug.security import check_password_hash
from app.models import Usuario
from werkzeug.security import generate_password_hash, check_password_hash
from flask_login import login_required, current_user
from flask_login import logout_user



# Ruta principal: muestra formulario y cantidad de usuarios
@app.route('/')
def index():
    return redirect(url_for('login'))



@app.route('/calcular', methods=['POST'])
@login_required
def calcular():
    edad = int(request.form['edad'])
    sexo = request.form['sexo']
    peso = float(request.form['peso'])
    altura = float(request.form['altura'])

    # Calcular IMC
    imc = round(peso / (altura ** 2), 2)

    # Clasificación
    if imc < 18.5:
        clasificacion = 'Bajo peso'
    elif imc < 24.9:
        clasificacion = 'Normal'
    elif imc < 29.9:
        clasificacion = 'Sobrepeso'
    else:
        clasificacion = 'Obesidad'

    # Guardar datos en la tabla usuarios
    cur = mysql.connection.cursor()
    cur.execute("""
        UPDATE usuarios
        SET edad = %s, sexo = %s, peso = %s, altura = %s, imc = %s, clasificacion = %s
        WHERE id = %s
    """, (edad, sexo, peso, altura, imc, clasificacion, current_user.id))
    mysql.connection.commit()

    # Insertar en la tabla registros
    cur.execute("""
        INSERT INTO registros (usuario_id, peso, altura)
        VALUES (%s, %s, %s)
    """, (current_user.id, peso, altura))
    mysql.connection.commit()
    cur.close()

    # Redirigir al plan semanal
    return redirect(url_for('planes', usuario_id=current_user.id))


@app.route('/historial')
def historial():
    cur = mysql.connection.cursor()

    # Registros de seguimiento (todos los datos)
    cur.execute("""
        SELECT u.id, u.nombre, r.peso, r.altura, r.fecha
        FROM registros r
        JOIN usuarios u ON u.id = r.usuario_id
        ORDER BY r.fecha DESC
    """)
    registros = cur.fetchall()

    # Lista única de usuarios que tienen registros
    cur.execute("""
        SELECT DISTINCT u.id, u.nombre
        FROM usuarios u
        JOIN registros r ON u.id = r.usuario_id
    """)
    usuarios_con_registros = cur.fetchall()

    cur.close()
    return render_template(
        'historial.html',
        registros=registros,
        usuarios=usuarios_con_registros
    )

@app.route('/nuevo_registro', methods=['GET', 'POST'])
def nuevo_registro():
    cur = mysql.connection.cursor()

    if request.method == 'POST':
        usuario_id = int(request.form['usuario_id'])
        peso = float(request.form['peso'])
        altura = float(request.form['altura'])

        # Guardar nuevo seguimiento
        cur.execute("""
            INSERT INTO registros (usuario_id, peso, altura)
            VALUES (%s, %s, %s)
        """, (usuario_id, peso, altura))
        mysql.connection.commit()

        # Recalcular IMC
        imc = round(peso / (altura ** 2), 2)

        if imc < 18.5:
            clasificacion = 'Bajo peso'
        elif imc < 24.9:
            clasificacion = 'Normal'
        elif imc < 29.9:
            clasificacion = 'Sobrepeso'
        else:
            clasificacion = 'Obesidad'

        # Actualizar clasificación e IMC en usuarios
        cur.execute("""
            UPDATE usuarios
            SET imc = %s, clasificacion = %s, peso = %s, altura = %s
            WHERE id = %s
        """, (imc, clasificacion, peso, altura, usuario_id))
        mysql.connection.commit()
        cur.close()

        # Redirigir al plan actualizado del usuario
        return redirect(url_for('planes', usuario_id=usuario_id))

    # GET: obtener lista de usuarios para el formulario
    cur.execute("SELECT id, nombre FROM usuarios")
    usuarios = cur.fetchall()
    cur.close()
    return render_template('nuevo_registro.html', usuarios=usuarios)

@app.route('/planes/<int:usuario_id>')
def planes(usuario_id):
    cur = mysql.connection.cursor()

    # Obtener datos del usuario y su clasificación
    cur.execute("SELECT nombre, clasificacion FROM usuarios WHERE id = %s", (usuario_id,))
    usuario = cur.fetchone()

    if not usuario:
        return "Usuario no encontrado"

    nombre, clasificacion = usuario

    # Obtener rutina semanal
    cur.execute("""
        SELECT dia, descripcion FROM rutinas
        WHERE clasificacion = %s
        ORDER BY FIELD(dia, 'Lunes','Martes','Miércoles','Jueves','Viernes','Sábado','Domingo')
    """, (clasificacion,))
    rutina_semana = cur.fetchall()

    # Obtener dieta semanal
    cur.execute("""
        SELECT dia, descripcion FROM dietas
        WHERE clasificacion = %s
        ORDER BY FIELD(dia, 'Lunes','Martes','Miércoles','Jueves','Viernes','Sábado','Domingo')
    """, (clasificacion,))
    dieta_semana = cur.fetchall()

    cur.close()

    return render_template(
        'planes.html',
        nombre=nombre,
        clasificacion=clasificacion,
        rutina=rutina_semana,
        dieta=dieta_semana
    )
@app.route('/reporte/<int:usuario_id>')
@login_required
def reporte(usuario_id):
    if current_user.id != usuario_id:
        return "Acceso no autorizado", 403

    cur = mysql.connection.cursor()
    cur.execute("SELECT nombre FROM usuarios WHERE id = %s", (usuario_id,))
    usuario = cur.fetchone()
    if not usuario:
        return "Usuario no encontrado"

    cur.execute("""
        SELECT DATE_FORMAT(fecha, '%%d/%%b/%%Y %%H:%%i') as fecha_hora, 
               ROUND(peso / (altura * altura), 2) as imc
        FROM registros
        WHERE usuario_id = %s
        ORDER BY fecha ASC
    """, (usuario_id,))
    datos = cur.fetchall()
    cur.close()

    fechas = [row[0] for row in datos]
    imcs = [row[1] for row in datos]

    def clasificar(imc):
        if imc < 18.5:
            return "Bajo peso"
        elif imc < 24.9:
            return "Normal"
        elif imc < 29.9:
            return "Sobrepeso"
        else:
            return "Obesidad"
    
    categorias = [clasificar(imc) for imc in imcs]

    return render_template(
        "reporte.html",
        nombre=usuario[0],
        fechas=fechas,
        imcs=imcs,
        categorias=categorias
    )

@app.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('perfil'))

    if request.method == 'POST':
        correo = request.form['correo']
        password = request.form['password']

        cur = mysql.connection.cursor()
        cur.execute("SELECT id, nombre, password, clasificacion FROM usuarios WHERE correo = %s", (correo,))
        user_data = cur.fetchone()
        cur.close()

        if user_data and check_password_hash(user_data[2], password):
            user = Usuario(*user_data)
            
            login_user(user)
            return redirect(url_for('perfil'))
        else:
            flash('Usuario o contraseña incorrectos', 'error')
            return redirect(url_for('login'))  # ✅ Redirige en lugar de renderizar

    return render_template('login.html')


@app.route('/registro', methods=['GET', 'POST'])
def registro():
    if request.method == 'POST':
        nombre = request.form['nombre']
        correo = request.form['correo']
        password = request.form['password']

        cur = mysql.connection.cursor()

        # Validar solo si el CORREO ya existe
        cur.execute("SELECT id FROM usuarios WHERE correo = %s", (correo,))
        correo_existe = cur.fetchone()

        if correo_existe:
            flash('El correo ya está registrado.', 'error')
            cur.close()
            return redirect(url_for('registro'))

        # Encriptar contraseña
        password_hash = generate_password_hash(password)

        # Insertar nuevo usuario (sin edad, peso, etc. todavía)
        cur.execute("""
            INSERT INTO usuarios (nombre, correo, password)
            VALUES (%s, %s, %s)
        """, (nombre, correo, password_hash))
        mysql.connection.commit()
        usuario_id = cur.lastrowid
        cur.close()

        # Iniciar sesión automáticamente (clasificación aún vacía)
        user = Usuario(usuario_id, nombre, password_hash, None)
        login_user(user)

        return redirect(url_for('completar_datos'))

    return render_template('registro.html')


@app.route('/completar_datos')
@login_required
def completar_datos():
    return render_template('completar_datos.html', nombre=current_user.nombre)

@app.route('/perfil')
@login_required
def perfil():
    # Traer datos actualizados del usuario desde la base
    cur = mysql.connection.cursor()
    cur.execute("""
        SELECT nombre, correo, edad, sexo, peso, altura, imc, clasificacion
        FROM usuarios
        WHERE id = %s
    """, (current_user.id,))
    datos = cur.fetchone()
    cur.close()

    return render_template(
        'perfil.html',
        nombre=datos[0],
        correo=datos[1],
        edad=datos[2],
        sexo=datos[3],
        peso=datos[4],
        altura=datos[5],
        imc=datos[6],
        clasificacion=datos[7],
        usuario_id=current_user.id
    )
@app.route('/historial_personal')
@login_required
def historial_personal():
    cur = mysql.connection.cursor()
    cur.execute("""
        SELECT r.peso, r.altura, 
               ROUND(r.peso / (r.altura * r.altura), 2) AS imc, 
               DATE_FORMAT(r.fecha, '%%d/%%b/%%Y') as fecha_formateada
        FROM registros r
        WHERE r.usuario_id = %s
        ORDER BY r.fecha DESC
    """, (current_user.id,))
    registros = cur.fetchall()
    cur.close()

    return render_template('historial_personal.html', registros=registros)


@app.route('/actualizar_datos', methods=['GET', 'POST'])
@login_required
def actualizar_datos():
    if request.method == 'POST':
        peso = float(request.form['peso'])
        altura = float(request.form['altura'])

        # Calcular nuevo IMC
        imc = round(peso / (altura ** 2), 2)

        # Clasificación
        if imc < 18.5:
            clasificacion = 'Bajo peso'
        elif imc < 24.9:
            clasificacion = 'Normal'
        elif imc < 29.9:
            clasificacion = 'Sobrepeso'
        else:
            clasificacion = 'Obesidad'

        cur = mysql.connection.cursor()

        # Insertar en registros
        cur.execute("""
            INSERT INTO registros (usuario_id, peso, altura)
            VALUES (%s, %s, %s)
        """, (current_user.id, peso, altura))

        # Actualizar en usuarios
        cur.execute("""
            UPDATE usuarios
            SET peso = %s, altura = %s, imc = %s, clasificacion = %s
            WHERE id = %s
        """, (peso, altura, imc, clasificacion, current_user.id))

        mysql.connection.commit()
        cur.close()

        flash('Datos actualizados exitosamente.', 'success')

        return redirect(url_for('perfil'))

    return render_template('actualizar_datos.html')


from xhtml2pdf import pisa
from io import BytesIO

from flask import make_response, render_template


@app.route('/reporte_pdf')
@login_required
def reporte_pdf():
    def clasificar(imc):
        if imc < 18.5:
            return "Bajo peso"
        elif imc < 24.9:
            return "Normal"
        elif imc < 29.9:
            return "Sobrepeso"
        else:
            return "Obesidad"

    cur = mysql.connection.cursor()
    cur.execute("""
        SELECT r.peso, r.altura, 
               ROUND(r.peso / (r.altura * r.altura), 2) AS imc, 
               DATE_FORMAT(r.fecha, '%%d/%%b/%%Y') as fecha
        FROM registros r
        WHERE r.usuario_id = %s
        ORDER BY r.fecha ASC
    """, (current_user.id,))
    datos = cur.fetchall()

    # Añadir la clasificación a cada registro
    registros = []
    for row in datos:
        peso, altura, imc, fecha = row
        categoria = clasificar(imc)
        registros.append((peso, altura, imc, fecha, categoria))

    # Obtener datos del usuario
    cur.execute("SELECT nombre, correo, edad, sexo FROM usuarios WHERE id = %s", (current_user.id,))
    usuario = cur.fetchone()
    cur.close()

    # Generar PDF
    rendered = render_template("reporte_pdf.html", usuario=usuario, registros=registros)
    pdf = BytesIO()
    pisa.CreatePDF(BytesIO(rendered.encode("utf-8")), dest=pdf)

    response = make_response(pdf.getvalue())
    response.headers['Content-Type'] = 'application/pdf'
    response.headers['Content-Disposition'] = 'inline; filename=reporte_imc.pdf'
    return response

@app.route('/logout')
@login_required
def logout():
    logout_user()
    flash('Has cerrado sesión exitosamente.', 'success')
    return redirect(url_for('login'))
