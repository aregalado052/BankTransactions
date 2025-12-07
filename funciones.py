import smtplib
import pycurl
from flask import jsonify
import io

from io import BytesIO
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from datetime import datetime, timedelta
import secrets
import random
import string
import json
import boto3
from sqlalchemy import exists
from sqlalchemy.exc import OperationalError
from app_init import db
from config import ENTORNO, API_KEY_MATCHPOINT
from models import ResetToken, User, Project, Horario, FranjaLuzServicio, LinkPistas
from funciones_tiempo import comparar_horas
from Funciones_Hytronik import estado_regulacion_pista_hytronik 

URL_LOCAL = "http://127.0.0.1:8000"
URL_WWW = "https://ledpadeliot.com"




if ENTORNO == "PRODUCCION":
    URL = URL_LOCAL
else :
    URL = URL_WWW


client = boto3.client('scheduler', region_name='eu-north-1')
TOKEN_EXPIRATION_TIME = timedelta(hours=1)

def generar_contrasena(longitud=9):

    print (__name__)
    if __name__ != "__main__":

        # Definir el conjunto de caracteres a utilizar
        caracteres = string.ascii_letters + string.digits
        # Generar una contraseña aleatoria
        contrasena = ''.join(random.choice(caracteres) for _ in range(longitud))
        print("Contraseña generada:", contrasena)
        return contrasena
    return None
    # Ejemplo de uso





def validate_reset_token(token):
    if __name__ != "__main__":

    # Obtener datos del token de la base de datos (puedes ajustar esto según tu implementación)
        token_data = get_token_data(token)
        if not token_data:
            return False  # Si no hay datos para el token, es inválido

        user_id = token_data.user_id
        expires_at = token_data.expires_at

        print("User ID:", user_id)
        print("Token expira en:", expires_at)
        print("Ahora:", datetime.now())
        # Verificar si el token ha expirado
        if datetime.now() > expires_at:

            print("El token ha expirado.")
            # Eliminar el token de la base de datos

            try :
                db.session.delete(token_data)
                db.session.commit()
                print("El token ha expirado y ha sido eliminado.")
            except OperationalError as e:
                db.session.rollback()
                print(f"Error operacional: {e}")
            return False  # El token es inválido
        return True  # El token es válido y se ha utilizado
    return False



def create_reset_token(user_id):
    if __name__ != "__main__":
    # Paso 1: Eliminar tokens existentes del usuario
        try :
            db.session.query(ResetToken).filter(ResetToken.user_id == user_id).delete()
            db.session.commit()   
        except OperationalError as e:
            db.session.rollback()
            print(f"Error operacional: {e}")

    # Genera un token seguro
        token = secrets.token_urlsafe(16)  # Puedes modificar el tamaño según sea necesario
        expires_at = datetime.now() + TOKEN_EXPIRATION_TIME  # El token expira en 1 hora
        created_at = datetime.now()
        # Crea un nuevo objeto de ResetToken
        new_token = ResetToken(user_id=user_id, token=token,
                               created_at= created_at,expires_at=expires_at)
        # Agrega el nuevo token a la sesión y confirma los cambios
        try :
            db.session.add(new_token)
            db.session.commit()
        except OperationalError as e:
            db.session.rollback()
            print(f"Error operacional: {e}")
        return token  # Devuelve el token, si necesitas mostrarlo o registrarlo
    


def get_user_id_from_token(token):
    
    if __name__ != "__main__":

        
        try :
            # Buscar el registro del token en la base de datos
            token_data = ResetToken.query.filter_by(token=token).first()

        except OperationalError as e:
            db.session.rollback()
            print(f"Error operacional: {e}")





        if token_data:
            return token_data.user_id  # Retorna el ID del usuario asociado al token
        else:
            return None  # Retorna None si el token no es válido o no se encuentra



def get_token_data(token):
    
    if __name__ != "__main__":

       
        try :
            # Buscar el registro del token en la base de datos
            token_data = ResetToken.query.filter_by(token=token).first()

        except OperationalError as e:
            db.session.rollback()
            print(f"Error operacional: {e}")

        if token_data:
            return token_data  # Retorna el token_data completo
        
        else:
            return None  # Retorna None si no se encuentra el token



def update_user_password(token, hashed_password):
    
    if __name__ != "__main__":

        # Buscar el registro del token en la base de datos para obtener el user_id
        try :
            # Buscar el registro del token en la base de datos
            token_data = ResetToken.query.filter_by(token=token).first()

        except OperationalError as e:
            db.session.rollback()
            print(f"Error operacional: {e}")

        if token_data:
            user_id = token_data.user_id  # Obtener el user_id del token

           

            try :
                # Buscar el usuario por su ID
                user = User.query.get(user_id)

            except OperationalError as e:
                db.session.rollback()
                print(f"Error operacional: {e}")
                return False

            if user:
                # Actualizar la contraseña del usuario
                user.password = hashed_password

                 # 🔥Eliminar el token de la base de datos

                try :
                    db.session.delete(token_data)

                    # Guardar los cambios en la base de datos
                    db.session.commit()

                except OperationalError as e:
                    db.session.rollback()
                    print(f"Error operacional: {e}")
                    return False


                return True  # Retorna True si la actualización fue exitosa
            else:
                print("2Token no encontrado en la base de datos.")
                return False  # Retorna False si no se encontró el usuario
            
        else:
            print("3Token no encontrado en la base de datos.")
            return False  # Retorna False si no se encontró el token
    
    return False  # Retorna False si no se encontró el token



def send_new_password(email, reset_token):
    
    if __name__ != "__main__":
        # Configuración del correo
        sender_email = "soporte@planetpower.es"
        sender_password = "Ppt946682011"
        recipient_email = email
        
        # Crear el mensaje
        message = MIMEMultipart()
        message["From"] = sender_email
        message["To"] = recipient_email
        message["Subject"] = "Solicitud de Nueva Contraseña"

        


        html_content = f"""
        <html>
        <head>
            <style>
                body {{
                    font-family: Times, sans-serif; /* Tipo de letra */
                    font-size: 20px;
                    color: #333;
                }}
                .signature {{
                    margin-top: 20px;
                    
                    color: #555;
                }}
            </style>
        </head>
       <body>
        <p>Estimado/a usuario:</p>
        <p>Hemos recibido una solicitud para restablecer tu contraseña. Si deseas restablecer tu contraseña, haz clic en el siguiente enlace:</p>
        <p><a href="{URL}/reset_password?token={reset_token}">Restablecer Contraseña</a></p>
        <p>Si no solicitaste este cambio, puedes ignorar este correo.</p>
        <p>Atentamente,</p>
        <p>El equipo de soporte</p>
    </body>
        </html>
        """

    # Adjuntar el contenido HTML al mensaje
    message.attach(MIMEText(html_content, "html"))

    # Cargar el contenido de la firma desde el archivo HTML
    with open("static/PPT email plantilla 2023 Angel P1.html", "r") as file:
        signature = file.read()

    # Adjuntar la firma al mensaje
    message.attach(MIMEText(signature, "html"))





      
    try:
        # Establecer la conexión con el servidor SMTP
        with smtplib.SMTP("smtp.planetpower.es", 587) as server:
            server.starttls()  # Activar TLS
            server.login(sender_email, sender_password)
            server.send_message(message)
            return ("Instruciones enviadas al coreo con éxito.", 1)
    except Exception as e:
        return (f"Error al enviar el correo: {e}",2)

# Ejemplo de uso

def create_scheduler_by_project(pid,uid):
    
    # Verificar en la BD si ya tiene un scheduler
    proyecto = Project.query.filter_by(pid=pid).first()
    print ("CREANDO ARN Proyecto", proyecto )

    if not proyecto:
        print(f"No se encontró un proyecto con pid={pid}")
        return None

    if proyecto.scheduler_name and proyecto.scheduler_arn:
        print(f"Scheduler ya existe para el club {pid}: {proyecto.scheduler_name}")
        return proyecto

    # Crear scheduler con boto3
    client = boto3.client('scheduler', region_name='eu-north-1')
    

    scheduler_name = f"scheduler-club-{pid}"
    lambda_arn = "arn:aws:lambda:eu-north-1:307946636882:function:playtomic-hytronik-pruebas-oficina"
    role_arn = "arn:aws:iam::307946636882:role/service-role/Rol_pruebas"
    print("UID",uid)
    print("PID", pid)
    response = client.create_schedule(
        Name=scheduler_name,
        ScheduleExpression="rate(2 minutes)",
        FlexibleTimeWindow={"Mode": "OFF"},
        

        Target={
            "Arn": lambda_arn,
            "RoleArn": role_arn,
            "Input": json.dumps({"pid": pid,
                                 "uid": uid,
                                 })
        }
    )

   

   

    try :
        Project.query.filter_by(pid=pid).update({
            'scheduler_name': scheduler_name,
            'scheduler_arn': response['ScheduleArn']
        })
      
        db.session.commit()

                   

    except OperationalError as e:
        db.session.rollback()
        print(f"Error operacional: {e}")



    print(f"Scheduler creado para club {pid}: {scheduler_name}")
    return response
    


def delete_scheduler_by_project(pid):
    
    

    try :
        # Buscar el proyecto en la base de datos
        proyecto = Project.query.filter_by(pid=pid).first()

    except OperationalError as e:
        db.session.rollback()
        print(f"Error operacional: {e}")



    if not proyecto:
        print(f"No se encontró un proyecto con pid={pid}")
        return None

    # Verificar si hay scheduler registrado
    if not proyecto.scheduler_name:
        print(f"No hay scheduler asociado al proyecto con pid={pid}")
        return None

    scheduler_name = proyecto.scheduler_name

    # Eliminar el scheduler en AWS
    client = boto3.client('scheduler', region_name='eu-north-1')
    try:
        client.delete_schedule(Name=scheduler_name)
        print(f"Scheduler eliminado en AWS: {scheduler_name}")
    except client.exceptions.ResourceNotFoundException:
        print(f"No se encontró el scheduler en AWS: {scheduler_name}")

    
    

    try :
        Project.query.filter_by(pid=pid).update({
            'scheduler_name': None,
            'scheduler_arn': None
        })
    
        db.session.commit()
        print(f"Campos scheduler limpiados en base de datos para pid={pid}")

                   

    except OperationalError as e:
        db.session.rollback()
        print(f"Error operacional: {e}")





    return True


def horario_basico_existe(pid):
    
    return db.session.query(
        exists().where(Horario.pid == pid).where(Horario.nombre == "default")
    ).scalar()


def parse_hora(hora_str):
    try:
        return datetime.strptime(hora_str, "%H:%M").time()
    except ValueError:
        return None

def validar_franja_horaria(hora_inicio_str, hora_fin_str, id_franja=None):
   
    errores = []

    if not hora_inicio_str or not hora_fin_str:
        errores.append("Las horas de inicio y fin son obligatorias.")
        return errores

    hora_inicio = parse_hora(hora_inicio_str)
    hora_fin = parse_hora(hora_fin_str)

    if not hora_inicio or not hora_fin:
        errores.append("Formato de hora inválido. Usa HH:MM.")
        return errores

    if comparar_horas(hora_inicio,hora_fin) :
        errores.append("La hora fin de la iluminación de sevicio debe ser posterior a la hora inicio.")
        return errores
    
   
    if id_franja:
        
        if hay_solapamiento(id_franja, hora_inicio, hora_fin):
            errores.append("La franja horaria se solapa con otra existente.")
            return errores

    return errores



def validar_horario_reservas(hora_inicio_str, hora_fin_str):
    
   
   
    
    errores = []

    if not hora_inicio_str or not hora_fin_str:
        errores.append("Las horas de inicio y fin de la reserva son obligatorias.")
        return errores

    hora_inicio = parse_hora(hora_inicio_str)
    hora_fin = parse_hora(hora_fin_str)

    if not hora_inicio or not hora_fin:
        errores.append("Formato de hora inválido. Usa HH:MM.")
        return errores

    if comparar_horas(hora_inicio,hora_fin) :
        errores.append("La hora fin del horario de reservas debe ser posterior a la hora de inicio.")
        return errores

    return


def hay_solapamiento(id_franja, hora_inicio, hora_fin):
    
    franja = FranjaLuzServicio.query.get(id_franja)
    if not franja:
        return False  # o lanzar excepción

    id_horario = franja.id_horario

    conflicto = FranjaLuzServicio.query.filter(
        FranjaLuzServicio.id_horario == id_horario,
        FranjaLuzServicio.id_franja != id_franja,
        FranjaLuzServicio.hora_inicio < hora_fin,
        FranjaLuzServicio.hora_fin > hora_inicio
    ).first()

    return conflicto is not None




def obtener_pistas_bd(pid, pistas_bd):
    """
    Obtiene las pistas de la base de datos para un proyecto específico.

    Args:
        pid (int): ID del proyecto.
        pistas_bd (list): Lista donde se almacenarán las pistas obtenidas.

    Returns:
        None
    """
    if __name__ != "__main__":
        try:
            pistas_encontradas = (
                    db.session.query(LinkPistas)
                    #.join(Project, LinkPistas.pid == Project.id)   # enlaza id ↔ pid
                    .filter(LinkPistas.pid == pid)                   
                    .all()
                )

           
            if pistas_encontradas:
                pistas_bd.extend(pistas_encontradas)
        except OperationalError as e:
            db.session.rollback()
            print(f"Error operacional: {e}")
    return

def estado_pista_hytronik(uid,nid,light_id):

    status_code, response_body, lightness = estado_regulacion_pista_hytronik(uid,nid,light_id)

    return  status_code, response_body, lightness


import urllib.parse

def get_access_tink_token(client_id, client_secret, code, redirect_uri):
    # Aquí va la lógica para configurar los bancos
    buffer = BytesIO()

    # Crear una instancia de Curl
    c = pycurl.Curl()

    url = "https://api.tink.com/api/v1/oauth/token"

    data = urllib.parse.urlencode({
        "client_id": client_id,
        "client_secret": client_secret,
        "code": code,
        "grant_type": "authorization_code",
        "redirect_uri": redirect_uri
    })

    headers = [
       
        
        "Accept: application/json",
        "Content-Type: application/x-www-form-urlencoded"
    ]

    c = pycurl.Curl()
    c.setopt(c.URL, url)
    c.setopt(c.POST, 1)
    c.setopt(c.POSTFIELDS, data)
    c.setopt(pycurl.SSL_VERIFYPEER, 0)
    c.setopt(pycurl.SSL_VERIFYHOST, 0)
    # Establecer tiempos de espera
    c.setopt(pycurl.CONNECTTIMEOUT, 10)  # Tiempo máximo para establecer la conexión
    c.setopt(pycurl.TIMEOUT, 30)         # Tiempo máximo total de la solicitud



    # Configurar encabezados

    
    c.setopt(c.HTTPHEADER, headers)

    # Capturar la respuesta
    c.setopt(c.WRITEDATA, buffer)

    # Ejecutar la solicitud
     
    try:
        c.perform()
        status_code = c.getinfo(pycurl.RESPONSE_CODE)
        response_body = buffer.getvalue().decode('utf-8')
        
    except pycurl.error as e:
        # Manejar errores de pycurl
        status_code = 500
        response_body = f"Error en la solicitud: {e}"
    finally:
        c.close()

    access_token = None
    if status_code == 200:
        try:
            data = json.loads(response_body)   # convierte el JSON en diccionario
            access_token = data.get("access_token")  # o data["access_token"] si quieres que falle si no existe

            print("ACCESS TOKEN:", access_token)
        except json.JSONDecodeError as e:
            print("Error al parsear JSON:", e)
    else:
        print("Error, código de estado:", status_code)
    print("Código de estado:", status_code)
    print("Cuerpo de la respuesta:", response_body)

    return status_code, access_token


def crear_enlace_autenticacion_tink(client_id):
    base_url = "https://link.tink.com/1.0/authorize"
    redirect_uri = "http://localhost:3000/callback"

    params = {
        "client_id": client_id,
        "redirect_uri": redirect_uri,
        "scope": "accounts:read,transactions:read,balances:read",
        "market": "ES",
        "locale": "es_ES",
        # opcional, por si quieres identificar la sesión
        "state": "prueba-angel-001"
    }

    query = urllib.parse.urlencode(params)
    full_url = f"{base_url}?{query}"
    return full_url


  
import io
import json

def obtener_cuentas(access_token):
    url = "https://api.tink.com/data/v2/accounts"
    buffer = io.BytesIO()

    headers = [
        f"Authorization: Bearer {access_token}",
        "Accept: application/json"
    ]

    c = pycurl.Curl()
    c.setopt(c.URL, url)
    c.setopt(c.HTTPGET, 1)
    c.setopt(pycurl.SSL_VERIFYPEER, 0)   # ⚠ En producción, poner a 1
    c.setopt(pycurl.SSL_VERIFYHOST, 0)   # ⚠ En producción, poner a 2
    c.setopt(pycurl.CONNECTTIMEOUT, 10)
    c.setopt(pycurl.TIMEOUT, 30)
    c.setopt(c.HTTPHEADER, headers)
    c.setopt(c.WRITEDATA, buffer)

    try:
        c.perform()
        status = c.getinfo(pycurl.RESPONSE_CODE)
        body = buffer.getvalue().decode("utf-8")
    finally:
        c.close()

    print("Status cuentas:", status)
    print("Body cuentas:", body)

    if status != 200:
        print("Error al obtener cuentas")
        return []

    data = json.loads(body)
    accounts = data.get("accounts", [])

    # Imprimir resumen bonito
    for acc in accounts:
        acc_id = acc.get("id")
        name = acc.get("name")
        
        # IBAN
        iban_obj = acc.get("identifiers", {}).get("iban", {})
        iban = iban_obj.get("iban")
        
        # Moneda (desde balances.booked.amount.currencyCode)
        currency = (
            acc.get("balances", {})
            .get("booked", {})
            .get("amount", {})
            .get("currencyCode")
        )

        acc_type = acc.get("type")
        print(f"- ID: {acc_id} | Nombre: {name} | IBAN: {iban} | Moneda: {currency} | Tipo: {acc_type}")


    return accounts


def decode_amount_value(value_dict):
    """
    Convierte el formato de Tink:
    { "unscaledValue": "339679", "scale": "2" }  ->  3396.79
    """
    if not value_dict:
        return 0.0
    unscaled = int(value_dict.get("unscaledValue", "0"))
    scale = int(value_dict.get("scale", "2"))
    return unscaled / (10 ** scale)

def obtener_transacciones(access_token, account_id):
    base_url = "https://api.tink.com/data/v2/transactions"

    params = {
        "accountId": account_id,
        # puedes añadir filtros de fecha luego
        # "startDate": "2025-01-01",
        # "endDate": "2025-12-31"
    }
    query = urllib.parse.urlencode(params)
    url = f"{base_url}?{query}"

    buffer = io.BytesIO()

    headers = [
        f"Authorization: Bearer {access_token}",
        "Accept: application/json"
    ]

    c = pycurl.Curl()
    c.setopt(c.URL, url)
    c.setopt(c.HTTPGET, 1)
    c.setopt(pycurl.SSL_VERIFYPEER, 0)   # en prod: 1
    c.setopt(pycurl.SSL_VERIFYHOST, 0)   # en prod: 2
    c.setopt(pycurl.CONNECTTIMEOUT, 10)
    c.setopt(pycurl.TIMEOUT, 30)
    c.setopt(c.HTTPHEADER, headers)
    c.setopt(c.WRITEDATA, buffer)

    try:
        c.perform()
        status = c.getinfo(pycurl.RESPONSE_CODE)
        body = buffer.getvalue().decode("utf-8")
    finally:
        c.close()

    print("Status transacciones:", status)
    print("Body transacciones:", body)

    if status != 200:
        print("Error al obtener transacciones")
        return []

    data = json.loads(body)
    transactions = data.get("transactions", [])

    # Resumen
    for tx in transactions:
        tx_id = tx.get("id")
        dates = tx.get("dates", {})
        booked_date = dates.get("booked") or dates.get("value")

        amount_info = tx.get("amount", {})
        value_obj = amount_info.get("value")
        currency = amount_info.get("currencyCode")
        amount = decode_amount_value(value_obj)

        desc = (
            tx.get("descriptions", {}).get("display")
            or tx.get("descriptions", {}).get("original")
        )

        print(f"{booked_date} | {amount:10.2f} {currency} | {desc} | id={tx_id}")

    return transactions


def estado_pista_playtomic(pista):
    
    
    buffer = BytesIO()

    # Crear una instancia de Curl
    c = pycurl.Curl()

    url = "https://m3.syltek.com//api/Activateligths?idresource="+ pista + "&apikey=9rgHGqjybKHSPfoqujz55zfW0MAhNoJyzNJRqrNBYazupv6Zx57wWRjMmvJ6ZbWZaktcHG0dG8f4aWHPQLVTsp&ignoreSunLigth=true&useExtrasPeriods=false"

    

    # Configurar la solicitud GET
    c.setopt(c.URL, url)
    c.setopt(c.WRITEDATA, buffer)  # Guardar respuesta en buffer

    # Ejecutar la solicitud
    c.perform()

    # Obtener el código de respuesta HTTP
    http_status = c.getinfo(c.RESPONSE_CODE)

    # Cerrar la conexión
    c.close()

    # Mostrar la respuesta
    print("Código de respuesta:", http_status)
    respuesta = buffer.getvalue().decode("utf-8")
    print("Respuesta:", buffer.getvalue().decode("utf-8"))
    return ( respuesta)


def obtener_link_pistas(pid: int) -> list[dict]:
    """
    Devuelve los registros de LinkPistas asociados a `pid`
    en el mismo formato que necesitas para tu variable `link_pistas`.
    """
    filas = (
        LinkPistas.query
        .filter_by(pid=pid, activa=True)
        .order_by(LinkPistas.pista_ht)      # opcional: orden alfabético
        .all()
    )

    print(f"Filas encontradas para pid={pid}: {len(filas)}")

    return [
        {
            "PistaPT":           f.pista_pt,
            "PistaHT":           f.pista_ht,
            "PistaMP":           f.pista_mp,
            "NombrePistaMP":     f.nombrepista_mp,
            "On/Off":            f.on_off,
            "Off":               f.off_valor,
            "On":                f.on_valor,
            "lightID":           f.light_id,
            "Pista D":           f.pista_d or "",
            "NID":               f.nid,                   
            "lightID_Pista D":   f.light_id_pista_d,
            "On Premium":        f.on_premium_valor or "",
            "On Campeonato":     f.on_campeonato_valor or "",   
            "Activa":            f.activa
        }
        for f in filas
    ]


URL_MATCHPOINT=  "https://padelclubcysoing-fr.matchpoint.com.es/services/api" #"http://3.

def petición_datos_matchpoint(url_peticion, data, headers):

    
        # Definir la URL y los datos   
    url = URL_MATCHPOINT + url_peticion

    # Configurar la respuesta
    buffer = BytesIO()

    # Crear una instancia de Curl
    c = pycurl.Curl()
    c.setopt(c.URL, url)
    c.setopt(c.POST, 1)
    c.setopt(c.POSTFIELDS, data)
    c.setopt(pycurl.SSL_VERIFYPEER, 0)
    c.setopt(pycurl.SSL_VERIFYHOST, 0)
    # Establecer tiempos de espera
    c.setopt(pycurl.CONNECTTIMEOUT, 10)  # Tiempo máximo para establecer la conexión
    c.setopt(pycurl.TIMEOUT, 30)         # Tiempo máximo total de la solicitud



    # Configurar encabezados

    
    c.setopt(c.HTTPHEADER, headers)

    # Capturar la respuesta
    c.setopt(c.WRITEDATA, buffer)

    # Ejecutar la solicitud
     
    try:
        c.perform()
        status_code = c.getinfo(pycurl.RESPONSE_CODE)
        response_body = buffer.getvalue().decode('utf-8')
        
    except pycurl.error as e:
        # Manejar errores de pycurl
        status_code = 500
        response_body = f"Error en la solicitud: {e}"
    finally:
        c.close()

    return status_code, response_body



def get_token_app_matchpoint():
   

    # Definir la URL y los datos
    url = "/Autorization.svc/GetToken"
    data = json.dumps({
        "User": "Integrations",
        "ApiKey": API_KEY_MATCHPOINT,
        "Password": "9e9e6a2f567c"
    })

    headers = [
       
        "Request-Origion: SwaggerBootstrapUi",
        "accept: application/json",
        "Content-Type: application/json"
    ]

    # Obtener la respuesta como string
    status_code,response_body = petición_datos_matchpoint(url, data, headers)

    data = json.loads(response_body)
    if status_code == 200 and data.get("OK") and not (data.get("Error") or ""):
        token = data.get("Token")
    else:
        raise ValueError(f"Petición fallida: {data.get('Error') or 'respuesta no OK'}")

    return token



def datos_pista_matchpoint(pista,token):

    url_peticion = "/automation/lights/basic.svc/Query"
    url = URL_MATCHPOINT + url_peticion  # asegúrate de que URL incluye http(s)://

    # Si la API quiere resource como string:
    payload = {"resource": str(pista)}   # o {"resource": "13"}
    # Si lo quiere numérico: payload = {"resource": int(pista)}

    headers_list = [
        "Content-Type: application/json",
        "Accept: application/json",
        f"token: {token}",                # tal y como lo pide tu doc
        f"apikey: {API_KEY_MATCHPOINT}",            # ojo: apikey en minúsculas
        # "Request-Origin: SwaggerBootstrapUi",  # solo si lo exige; tu doc no lo pide
    ]

    buffer = BytesIO()
    c = pycurl.Curl()
    try:
        c.setopt(c.URL, url)
        c.setopt(c.POST, True)
        c.setopt(c.POSTFIELDS, json.dumps(payload))  # una sola vez; payload es dict
        c.setopt(c.HTTPHEADER, headers_list)         # <-- faltaba
        c.setopt(c.WRITEDATA, buffer)
        # c.setopt(c.VERBOSE, True)  # útil para depurar si aún da 400
        c.perform()
        http_status = c.getinfo(c.RESPONSE_CODE)
    finally:
        c.close()

    body = buffer.getvalue().decode("utf-8-sig", errors="replace")

    print("Código de respuesta:", http_status)
    print("Respuesta:", body)
    

    try:
        data = json.loads(body)              # <- body -> dict
        is_on = (str(data.get("Switch", "")).strip().upper() == "ON")
    except Exception:
        is_on = False

    print("is_on:", is_on)
    print("http_status:", http_status)

    return http_status, is_on

def estado_reserva_pista(pista,project):
    if project.s_reservas == "playtomic" :

        return estado_pista_playtomic(pista["PistaPT"])
    
    elif project.s_reservas == "aleatorio" :

        print("Estado pista aleatorio")

        return random.choice(["true", "false"])
    elif project.s_reservas == "matchpoint" :
        
        estado, respuesta = estado_pista_matchpoint(pista["PistaMP"])
        print("Estado pista matchpoint:", estado)       
        return respuesta
    
def estado_pista_matchpoint(pista):
    """
    Devuelve (status_code:int, is_on:bool)
    is_on = True si Switch == 'ON', False si 'OFF' o si no se puede parsear.
    """
    token = get_token_app_matchpoint()
    status, body = datos_pista_matchpoint(pista, token)  # ← desempaqueta la tupla
    print("Respuesta completa:", body)
    print("Código de estado:", status)

    is_on = False
    if status == 200 and isinstance(body, (str, bytes, bytearray)):
        if isinstance(body, (bytes, bytearray)):
            body = body.decode("utf-8", "replace")
        i = body.find("{")
        if i != -1:
            body = body[i:]
        try:
            data = json.loads(body)
            is_on = (str(data.get("Switch") or "").strip().upper() == "ON")
        except json.JSONDecodeError:
            pass
    print("is_on:", is_on)
    return status, "true" if is_on else "false"    