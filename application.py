
import json
from datetime import datetime,date


from flask import (flash, jsonify, make_response, redirect, render_template,
                   request, session, url_for, Response)
from flask_babel import Babel, _
from flask_jwt_extended import (create_access_token, get_jwt_identity,
                                jwt_required, set_access_cookies)
from sqlalchemy import and_, asc, case
from sqlalchemy.exc import IntegrityError, OperationalError
from sqlalchemy.orm import joinedload

from app_init import bcrypt, create_app, db
from creacion_BD import crear_base_si_no_existe
from funciones import (create_reset_token,
                       create_scheduler_by_project,
                       delete_scheduler_by_project, horario_basico_existe,
                       send_new_password, update_user_password,
                       validar_franja_horaria, validar_horario_reservas,
                       validate_reset_token, obtener_pistas_bd,estado_pista_playtomic,
                       obtener_link_pistas,get_token_app_matchpoint,obtener_cuentas,
                       estado_pista_matchpoint,crear_enlace_autenticacion_tink,obtener_transacciones,
                       get_access_tink_token)

from Funciones_Hytronik import (apagar_pista,
                                obtener_datos_appi_hytronik, regular_pista,
                                obtener_pistas_hytronik)
from funciones_tiempo import (hora_cambio_ciclo, hora_referencia,
                              normalizar_hora_hhmm, obtener_resumen_horarios_mes)
from models import (AsignacionMensual, FranjaLuzServicio, Horario, Project,
                    User,AsignacionSemanal,AsignacionDiaria, LinkPistas,Account)
from config import  LAMBDA
if LAMBDA == False : 
    from Playtomic_Hytronik_Pruebas_oficina   import lambda_handler 

#from Playtomic_Hytronik_Pruebas_oficina import lambda_handler

#from models import User, db

UID_HYTRONIK=766
application = create_app()

@application.template_filter('escapejs')
def escapejs_filter(s):
    return json.dumps(str(s))[1:-1]




@application.route('/')
def index():
    
    session.pop('_flashes', None)  # Limpia mensajes pendientes manualmente
   
    #lambda_handler(24516, 766)

    return render_template('login.html')





def get_locale():

    lang = session.get('lang') or request.cookies.get('lang') or 'es'
    # Normaliza: solo letras minúsculas (ej. "en-us" -> "en")
    print("Idioma activo:", lang)
    if lang:
        # Si el idioma tiene un guion, tomamos solo la parte antes del guion
        # Ejemplo: 'en-us' -> 'en'
        # Esto es útil si se quiere normalizar a un código de idioma más simple
        return lang.split('-')[0].lower()

        # Si no hay idioma en la sesión, lo forzamos a español
    session['lang'] = 'es'
    return 'es'
    


babel = Babel(application, locale_selector=get_locale)


@application.route('/set_language', methods=['POST'])
def set_language():

    lang = request.form.get('language', 'es')
    next_page = request.form.get('next') or url_for('index') 
    # Normaliza si es necesario
    lang = lang.split('-')[0]  # 'en-us' -> 'en'
    session['lang'] = lang
    resp = make_response(redirect(next_page))

    #resp = make_response(redirect(request.referrer or '/'))
    print("🔍 Referrer:", request.referrer) 
    print("resp", resp)
    resp.set_cookie('lang', lang)
    print("set_language", lang)
    return resp

    
   


   

@application.context_processor
def inject_get_locale():
    return dict(get_locale=get_locale)

@application.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        session.pop('_flashes', None)  # Limpia mensajes pendientes manualmente
        data = request.get_json()  # Obtener datos en formato JSON

        email = data.get('email')
        password = data.get('password')

        try:
            user = User.query.filter_by(email=email).first()
        except OperationalError as e:
            db.session.rollback()
            flash(_("Error Operacional."), 'error')
            return jsonify({"msg": _("Error operacional")}), 500

        if user is None:
            flash(_("El email facilitado no existe"), 'error')
            return jsonify({"msg": _("El email facilitado no existe")}), 401
        else:
            try:
                projects = Project.query.filter_by(uid=user.uid).all()
            except OperationalError as e:
                db.session.rollback()
                flash(_("Error Operacional."), 'error')
                return jsonify({"msg": _("Error operacional")}), 500

            if len(projects) > 1:
                session['clubs'] = [
                    {"pid": p.pid, "name": p.name} for p in projects
                ]
                clubs = session['clubs']
                ruta_login = '/club_selection'
                pid = None
                name = None

            elif len(projects) == 1:
                pid = projects[0].pid
                name = projects[0].name
                ruta_login = projects[0].ruta_login
                clubs = [{"pid": pid, "name": name}]

            else:
                return redirect(url_for('logout'))

            if user and bcrypt.check_password_hash(user.password, password):
                #access_token = create_access_token(identity=str({'email': user.email}))
                access_token = create_access_token(identity=user.email)

                session['email'] = user.email
                session['access_token'] = access_token

                # Creamos primero el diccionario de datos
                response_data = {
                    "msg": _("Login exitoso"),
                    "uid": user.uid,
                    "ruta_login": ruta_login,
                    "clubs": clubs
                }

                if pid is not None:
                    response_data["pid"] = pid

                # Convertimos el dict a JSON, y luego lo envolvemos con make_response
                json_response = jsonify(response_data)
                response = make_response(json_response)

                # Establecemos la cookie JWT
                set_access_cookies(response, access_token)

                return response

            flash(_("Contraseña incorrecta."), 'error')
            return jsonify({"msg": _("Contraseña incorrecta.")}), 401
    session.pop('_flashes', None)  # Limpia mensajes pendientes manualmente
    return render_template('login.html')
                

        
    

#@app.route('/register', methods=['GET', 'POST'])
#def register():
#    if request.method == 'POST':
#        username = request.form['username']
#        password = request.form['password']
        # Aquí iría la lógica de registro

@application.route('/register', methods=[ 'GET','POST'])
def register():
    
   
    if request.method == 'POST':
        
        data = request.get_json()
       
        username = data.get('username')
        email = data.get('email')
        password = data.get('password')
        
       

        try :
            user = User.query.filter_by(username=username).first()
        except OperationalError as e:
            db.session.rollback()
            print(f"Error operacional: {e}")
            flash("Error Operacional.", 'error')
            return jsonify({"msg": "Error operacional"}), 500


        if user:
            print (username)
            uid = user.uid

            

            
            


            try :
                #Buscar  cunato clubs tiene es uid
                existing_user_email = User.query.filter( (User.email == email)).first()
            except OperationalError as e:
                db.session.rollback()
                print(f"Error operacional: {e}")
                flash("Error Operacional.", 'error')
                return jsonify({"msg": "Error operacional"}), 500




            # Verificar si el usuario ya existe
            if existing_user_email:  

                print ("existing_user_email", existing_user_email.email)         

                return jsonify({"msg": "La dirección de email ya esá registrada"}), 401
            
            else :    

                print (" NO existing_user_email")
               
                hashed_password = bcrypt.generate_password_hash(password).decode('utf-8')

                
                if not user.email :
                   

                    

                    try :
                        User.query.filter_by(username=username).update({
                        'email': email,
                        'password': hashed_password})

                    
                        print  ("User_email", email)
                        db.session.commit()
               

                    except OperationalError as e:
                        db.session.rollback()
                        print(f"Error operacional: {e}")
                        flash("Error Operacional.", 'error')
                        return jsonify({"msg": "Error operacional"}), 500





                else :

                    print  ("User_email2", email)
                    # Aquí iría la lógica de autenticación
                   
                    try :
                        new_user = User(username=username, email=email, password=hashed_password, uid=uid, uid_hytronik=UID_HYTRONIK)
                        db.session.add(new_user)
                        db.session.commit()


                    except OperationalError as e:
                        db.session.rollback()
                        print(f"Error operacional: {e}")
                        flash("Error Operacional.", 'error')
                        return jsonify({"msg": "Error operacional"}), 500


                    





                flash("Usuario registrado con éxito.", 'success')
                flash("Por favor, inicie sesión.", 'success')
                return redirect(url_for('login'))  # Redirigir al formulario de login


                #return jsonify({"msg": "Usuario registrado correctamente"}), 200
        
        else : 
            
            existe_usuario = db.session.query(User).first()

            if existe_usuario:
                return jsonify({"msg": "El usuario no existe"}), 404
            else:
                print ("admin")
                username = "admin"
                print (email)
                print (password)
                hashed_password = bcrypt.generate_password_hash(password).decode('utf-8')

                
                try :
                        
                    new_user = User(username=username, email=email, password=hashed_password,uid=766)
                    db.session.add(new_user)
                    db.session.commit()
                    flash("Usuario registrado con éxito.", 'success')
                    flash("Por favor, inicie sesión.", 'success')


                except OperationalError as e:
                    db.session.rollback()
                    flash("Error Operacional.", 'error')
                    print(f"Error operacional: {e}")

                return redirect(url_for('login'))  # Redirigir al formulario de login
                
                #return jsonify({"msg": "El usuario admin se ha registrado"}), 200



        
        
        
           
  
    
    return render_template('register.html')





@application.route('/forgot_password', methods=[ 'GET','POST'])


def forgot_password():
    if request.method == 'POST':


        
        #data= { "username": 'aregalado', "password": 'Madrid01' }
        data = request.get_json()  # Obtener datos en formato JSON         
        email = data.get('email')
        

       
       

       

        try :
                        
            user = User.query.filter_by(email=email).first()            

        except OperationalError as e:
            db.session.rollback()
            print(f"Error operacional: {e}")
            flash("Error Operacional.", 'error')
            return jsonify({"msg": "Error operacional"}), 500




        if user :
           

            
            reset_token = create_reset_token(user.id) # Genera un token seguro


            
            # Llamar a la función para enviar el correo con el token
            respuesta = send_new_password(email, reset_token)

            if (respuesta == "error"): 
                    
                return jsonify({"msg":"error al enviar el correo" }), 404
            else :

                flash ("Instrucciones enviadas con exito por email ")
               
                        

                return jsonify({"msg":"Cooreo enviado con éxito" }), 200
        
            


       

        

        
                
            

        return jsonify({"msg": "No existe la dirección de correo"}), 401
    else : 
      
        



        return render_template('Forgot_password.html')





@application.route('/reset_password', methods=['GET', 'POST'])
def reset_password():
    if request.method == 'POST':
        token = request.form.get('token')
        new_password = request.form.get('new_password')

        

        # (Aquí deberías validar el token primero)
        if validate_reset_token(token):
            # Si el token es válido, actualizar la contraseña en la base de datos
            hashed_password = bcrypt.generate_password_hash(new_password).decode('utf-8')
            
        
            if update_user_password(token, hashed_password):
                    flash("Contraseña restablecida con éxito.", 'success')
                    flash("Por favor, inicie sesión.", 'success')
                    return redirect(url_for('login'))  # Redirigir al formulario de login
            else:
                    flash("No se pudo actualizar la contraseña.", 'error')
                    return redirect(url_for('reset_password'))  # Redirigir de nuevo a restablecer contraseña
        


        else : 
            

            flash("Tiempo máximo expirado para restablecer la contraseña.", 'error')
            flash("Por favor, vuelva a intentarlo", 'error')
            return redirect(url_for('login'))  # Redirigir al formulario de login
    
    
    
        

    # Si es un GET, mostrar el formulario
    token = request.args.get('token')

    
    return render_template('reset_password.html', token=token)

#@jwt_required()

@application.route("/load_data", methods=[ 'GET','POST'])

@jwt_required()
def load_data():
    if request.method == 'GET':
        uid = request.args.get('uid')
        if uid is None:
            uid = session.get('uid')
            pid = session.get('pid')

        else:
            pid = request.args.get('pid')
        print ("load_data get  uid", uid)
        print ("load_data get  pid", pid)   

        session['uid'] = uid  # Guardar el uid en la sesión
        session['pid'] = pid
        project = Project.query.filter_by(pid=pid).first()      
        session['project_name'] = project.name
        

        access_token = session.get('access_token')  # ✅ Recuperas el token desde la sesión
        
        if not access_token:
            # Manejo de error si no hay token en sesión
            return "Token no encontrado en sesión", 401

        
              
        response = make_response(render_template(
            'load_data.html',
            uid=uid,
            pid=pid,
            ruta_login = "/load_data"            
            
        ))

        # 🔐 Guardar el token como cookie segura
        set_access_cookies(response, access_token)

        return response

       
        
        
        

       
    else: 

        
        
        
        data = request.get_json(force=True)  # ✅ fuerza a interpretar como JSON
        uid = session.get('uid')
        pid = session.get('pid')
        
        
        print ("load_data post  uid", uid)
        print ("load_data post  pid", pid)
        

        


       
        try :
                        
            project = Project.query.filter_by(pid=pid, uid=uid).first()            

        except OperationalError as e:
            db.session.rollback()
            print(f"Error operacional: {e}")
            flash("Error Operacional.", 'error')
            return jsonify({"msg": "Error operacional"}), 500
       
        
        try :
                        
            account = Account.query.filter_by(uid=uid).first()            

        except OperationalError as e:
            db.session.rollback()
            print(f"Error operacional: {e}")
            flash("Error Operacional.", 'error')
            return jsonify({"msg": "Error operacional"}), 500
        
      

       

           
      
        link_pistas = obtener_link_pistas(pid)

        print("LINK_PISTAS prueba", link_pistas)
            
          


        if not link_pistas:
            numero_link_pistas = 0
            scheduler_name = ""
            scheduler_arn = ""

        else :       
            numero_link_pistas = len(link_pistas)
            if isinstance(link_pistas, dict):
                link_pistas = [link_pistas]  # Convertir a lista si es un solo diccionario
         
       
            scheduler_name = ""
            scheduler_arn = ""
        
        
            if   not project.scheduler_name:
                
        
                
                scheduler_name = ""
                scheduler_arn = ""

            else :
                if (project.scheduler_arn) :
                    scheduler_arn = project.scheduler_arn
                    scheduler_name = project.scheduler_name
                else :
                    scheduler_name = ""
                    scheduler_arn = ""

        access_token = session.get('access_token')  # ✅ Recuperas el token desde la sesión
            
        if not access_token:
            # Manejo de error si no hay token en sesión
            return "Token no encontrado en sesión", 401

        print ("S_RESERVAS", project.s_reservas)
        print ("numero de link Pisas", numero_link_pistas)
        if not scheduler_arn :
            scheduler_arn, scheduler_name = plug_booking_system()
            
        response = make_response(render_template(
            'main_page.html',
            uid=uid,
            pid=pid,            
            project_name=project.name,
            link_pistas=link_pistas,
            s_reservas= project.s_reservas,
            scheduler_arn=scheduler_arn,
            scheduler_name=scheduler_name,
            numero_link_pistas=numero_link_pistas,
            user_name = account.name if account else None                         
        ))

        # 🔐 Guardar el token como cookie segura
        set_access_cookies(response, access_token)

        print ("RESPUESTA",uid, pid, project.name, link_pistas,project. s_reservas, scheduler_arn, scheduler_name)

        return response
            







        
               
       # Renderea la plantilla
    
@jwt_required()
@application.route('/get_pistas', methods=['POST'])
def get_pistas():
    uid = session.get('uid')
    pid = session.get('pid')
    link_pistas = request.json.get('link_pistas')  # ✅ capturamos esto

    print("LINK PISTAS 3 GET ", link_pistas)

   

    try :
                        
        uid_hytronik =  User.query.filter_by(uid=uid).first()
    except OperationalError as e:
        db.session.rollback()
        print(f"Error operacional: {e}")
        flash("Error Operacional.", 'error')
        return jsonify({"msg": "Error operacional"}), 500



    

   

      
    status,response_body, link_pistas= obtener_datos_appi_hytronik (UID_HYTRONIK,link_pistas=link_pistas)

  

    access_token = session.get('access_token')  # ✅ Recuperas el token desde la sesión
            
    if not access_token:
       # Manejo de error si no hay token en sesión
        return "Token no encontrado en sesión", 401

    
   

    # Convertimos el dict a JSON, y luego lo envolvemos con make_response
    json_response = jsonify(link_pistas), status  # 👈 Devolvemos un JSON directamente
    response = make_response(json_response)

    # Establecemos la cookie JWT
    set_access_cookies(response, access_token)

    return response

   
   


@application.route('/main_page', methods=[ 'GET','POST'])

@jwt_required()



def main_page():
   
   
    
    if request.method == 'POST':
        data = request.json
        application.logger.info('Datos recibidos: %s', data)
        print ("if POST")
    
   
    else: 

        print ("enviando dtos del GET main page")
        uid = request.args.get('uid')
        project_name = request.args.get('project_name')
        link_pistas = request.args.get('link_pistas')
    
       #access_token = session.get('access_token')  # ✅ Recuperas el token desde la sesión
            
        #f not access_token:
            # Manejo de error si no hay token en sesión
         #  return "Token no encontrado en sesión", 401

            
                
        response = make_response(render_template(
            'main_page.html',
            uid=uid,
            project_name=project_name,
            link_pistas=link_pistas,
            numero_link_pistas= len(link_pistas) if link_pistas else 0
            
        ))

        #response = jsonify({
        #    "uid": uid,
        #    "project_name": project_name,
        #    "link_pistas": link_pistas,
        #    "numero_link_pistas": len(link_pistas) if link_pistas else 0
        #
        #})

        # 🔐 Guardar el token como cookie segura
        set_access_cookies(response, access_token)

        return response

       

               
       # Renderea la plantilla
    


#@application.route('/plug_booking_system', methods=[ 'GET','POST'])

#@jwt_required()



def plug_booking_system():
   
   
    print ("PLUG BOOKING SYSTEM")
    #if request.method == 'POST':
    #    data = request.json
    #    application.logger.info('Datos recibidos: %s', data)
    #   print ("if POST")
    
   
    #else: 
    uid = session.get('uid')
    pid = session.get('pid')

    
    

    try :
                    
        project = Project.query.filter_by(pid=pid).first()
        user = User.query.filter_by(uid=uid).first()

    except OperationalError as e:
        db.session.rollback()
        print(f"Error operacional: {e}")
        flash("Error Operacional.", 'error')
        return jsonify({"msg": "Error operacional"}), 500


        
            

    if not project:
        return "Proyecto no encontrado", 404
    
    if   not project.scheduler_name:
        
    
        
        respuesta=create_scheduler_by_project(pid,user.uid_hytronik)
        scheduler_arn = respuesta['ScheduleArn']

    else :
        if (project.scheduler_arn) :scheduler_arn = project.scheduler_arn
        else :
            delete_scheduler_by_project(pid)
            respuesta=create_scheduler_by_project(pid,user.uid_hytronik)
            scheduler_arn = respuesta['ScheduleArn']

    #project = Project.query.filter_by(pid=pid).first()   

    print ("scheduler_name", project.scheduler_name)
    print ("scheduler_arn", scheduler_arn)
    print ("uid", uid)
    print ("pid", pid)  
    print ("project_name", project.name)




    #access_token = session.get('access_token')  # ✅ Recuperas el token desde la sesión
        
    #if not access_token:
        # Manejo de error si no hay token en sesión
    #    return "Token no encontrado en sesión", 401

        
            
    #response = make_response(render_template(
        #'plug_booking_system.html',
    # 3   uid=uid,
    #   pid=pid,            
    #    project_name=project.name,
    #    scheduler_arn=scheduler_arn,
   #     scheduler_name= project.scheduler_name,
        
    #))

    # 🔐 Guardar el token como cookie segura
    #set_access_cookies(response, access_token)

    return  scheduler_arn, project.scheduler_name







       
        
       


        
        #print  ("GET", uid)
    #current_user = get_jwt_identity()
   
    #print ("salgo de GET")
    #return (render_template('plug_booking_system.html'))


@application.route('/reservas', methods=[ 'GET','POST'])

@jwt_required()



def reservas():

    if request.method == 'POST':
        data = request.json
        application.logger.info('Datos recibidos: %s', data)
        print ("if POST")
    
   
    else: 

       
       
        return render_template(


            'reservas.html',
           
        )



@application.route('/set_light', methods=[ 'POST'])

@jwt_required()



def set_light():

    if request.method == 'POST':
        data = request.json
        
        
        data = request.get_json()
        uid = UID_HYTRONIK
        nid = data.get('nid')
        lightID = data.get('lightID') 
        brightness = data.get('brightness')
        print("BRIGHT", brightness)
        print("NID", nid)  
        print("LIGHTID", lightID)
        print("UID", uid)
        status_code, response_body =regular_pista( uid,nid,lightID,brightness)
   

        response_json = json.loads(response_body)
        print("RESPUESTA", response_json)
        print("STATUS", status_code)
        return response_json, status_code

@application.route('/set_off_light', methods=[ 'POST'])

@jwt_required()
def set_off_light():

    if request.method == 'POST':
        data = request.json
        
        
        data = request.get_json()
        uid = UID_HYTRONIK
        nid = data.get('nid')
        lightID = data.get('lightID') 
        
        status_code, response_body =apagar_pista(uid,nid,lightID)

        
        response_json = json.loads(response_body)
   
        return response_json, status_code
   



@application.route('/club_selection', methods=['GET', 'POST'])
@jwt_required()
def club_selection():
    if request.method == 'POST':
        data = request.json
        application.logger.info('Datos recibidos: %s', data)
        print("if POST")
        return '', 204

    # ✅ Obtenemos identidad desde el token JWT
    identity = get_jwt_identity()
    print("Usuario autenticado:", identity)

    clubs = session.get('clubs', [])

    uid = request.args.get('uid')
    session['uid'] = uid
    pid = request.args.get('pid')
    session['pid'] = pid
    ruta_login = request.args.get('ruta_login')

    print("club_selection")
    print("uid", uid)
    print("pid", pid)
    print("ruta_login", ruta_login)

    if not clubs:
        flash("No hay clubs disponibles", "error")
        return redirect('/login')

    # 🔁 Ya no necesitamos comprobar ni recuperar el token manualmente
    response = make_response(render_template(
        'club_selection.html',
        uid=uid,
        pid=pid,
        ruta_login=ruta_login,
        clubs=clubs
    ))

    return response
        
            
@application.route('/buscar_clubs', methods=['GET'])
def buscar_clubs():
    

    try :
        query = request.args.get('q', '').lower()
        all_clubs = session.get('clubs', [])            
               
    except OperationalError as e:
        db.session.rollback()
        print(f"Error operacional: {e}")
        flash("Error Operacional.", 'error')
        return jsonify({"msg": "Error operacional"}), 500


    # Filtrar solo los que contengan el texto en el nombre
    filtered_clubs = [
        club for club in all_clubs
        if query in club['name'].lower()
    ]

    access_token = session.get('access_token')  # ✅ Recuperas el token desde la sesión

    print ("ACCES", access_token)

    if not access_token:
            # Manejo de error si no hay token en sesión
            return "Token no encontrado en sesión", 401


              
    response = make_response(render_template(
        'club_selection.html',
        query =query,
        clubs=filtered_clubs
    ))

        # 🔐 Guardar el token como cookie segura
    set_access_cookies(response, access_token)

    return response




    

@application.route('/club_timetable')
@jwt_required()
def club_timetable():

    pid = session.get('pid')
    # Lógica para manejar el pid
    project_name = request.args.get('project_name')
    s_reservas = request.args.get('s_reservas')

   

   

    if (horario_basico_existe(pid)):
        print  ("El horario básico existe" )
        nombre = ""
    else:
        print("No se encontró un horario con ese nombre para el PID proporcionado.")
        nombre="default"


   
    horario = Horario.query.filter_by(pid=pid, nombre="default").first()
    horarios = Horario.query.filter_by(pid=pid).order_by(
        case(
            (Horario.nombre == "default", 0),
            else_=1
        ),
        asc(Horario.nombre)
    ).all()


    access_token = session.get('access_token')  # ✅ Recuperas el token desde la sesión

    if not access_token:
            # Manejo de error si no hay token en sesión
            return "Token no encontrado en sesión", 401


              
    response = make_response(render_template(
        'club_timetable.html',
        pid=pid,
        horario=horario,
        project_name=project_name,
        nombre=nombre,
        horarios=horarios,
        s_reservas=s_reservas,
        datos_franjas_servicio=None
    ))

        # 🔐 Guardar el token como cookie segura
    set_access_cookies(response, access_token)

    return response



    

@application.route('/crear_horario', methods=['GET', 'POST'])
@jwt_required ()
def crear_horario():
    pid = session.get('pid')
    project_name = request.args.get('project_name')
    
   
    if request.method == 'POST':
        try:
            usar_iluminacion_servicio = 'iluminacion_servicio' in request.form
            hora_ini_ilum_servicio = request.form['hora_inicio_iluminacion']
            hora_fin_ilum_servicio = request.form['hora_fin_iluminacion']
            hora_inicio = normalizar_hora_hhmm(request.form['hora_inicio'])
            hora_fin = normalizar_hora_hhmm(request.form['hora_fin'])
            nombre = request.form['nombre_personalizado']
            if nombre == _("Básico o por defecto"):
                nombre = "default"
            nuevo_horario = Horario(
                    nombre=nombre,
                    pid=pid,
                    hora_inicio=request.form['hora_inicio'],
                    hora_fin=request.form['hora_fin'],              
                    iluminacion_servicio=usar_iluminacion_servicio,
                    )
            

            errores_horario = validar_horario_reservas(hora_inicio, hora_fin)
              
            
            if (errores_horario) :
                for e in errores_horario:
                    flash(e, 'error')
                
            else:        
            # ➕ Crear nuevo horario
                
                

                if usar_iluminacion_servicio and hora_ini_ilum_servicio and hora_fin_ilum_servicio:
                    errores_franja = validar_franja_horaria(
                        hora_ini_ilum_servicio,
                        hora_fin_ilum_servicio,
                        id_franja=None
                    )
                    if errores_franja:
                        for e in errores_franja:
                            flash(e, 'error')
                        db.session.rollback()
                    else:
                        db.session.add(nuevo_horario)
                        db.session.flush()  # obtiene el ID
                        nueva_franja = FranjaLuzServicio(
                            id_horario=nuevo_horario.id_horario,
                            hora_inicio=hora_ini_ilum_servicio,
                            hora_fin=hora_fin_ilum_servicio
                        )
                        db.session.add(nueva_franja)
                        db.session.commit()
                        flash('Horario creado exitosamente.', 'success')
                else:
                    db.session.add(nuevo_horario)
                    db.session.commit()
                    flash('Horario creado exitosamente.', 'success')

        except IntegrityError:
            
            db.session.rollback()
            flash("Ya existe un horario con ese nombre.", 'error')

        
    else: nuevo_horario = None
        


        

   
       
    

    horarios = Horario.query.filter_by(pid=pid).order_by(
            case(
                (Horario.nombre == "default", 0),
                else_=1
            ),
            asc(Horario.nombre)
        ).all()

    access_token = session.get('access_token')  # ✅ Recuperas el token desde la sesión

    if not access_token:
            # Manejo de error si no hay token en sesión
            return "Token no encontrado en sesión", 401


              
    response = make_response(render_template(
         'club_timetable.html',
        horario=nuevo_horario,
        nombre ='',
        horarios=horarios,
        pid=pid,
        project_name=project_name,
        datos_franjas_servicio= None
    ))

        # 🔐 Guardar el token como cookie segura
    set_access_cookies(response, access_token)

    return response






@application.route('/editar_horario/<int:id_horario>', methods=['GET', 'POST'])
def editar_horario(id_horario):
    
    horario = Horario.query.get_or_404(id_horario)
    project = Project.query.filter_by(pid=horario.pid).first()
    project_name = project.name if project else "Proyecto no encontrado"
    horarios = Horario.query.filter_by(pid=horario.pid).order_by(
        case(
            (Horario.nombre == "default", 0),
            else_=1
        ),
        asc(Horario.nombre)
    ).all()

    
    if request.method == 'GET':
        
        usar_iluminacion_servicio = request.args.get('usar_iluminacion_servicio') == 'True'
       
        if usar_iluminacion_servicio:
            id_franja = request.args.get('id_franja')
            
            if id_franja== None:
               
                franjas_servicio = (
                    db.session.query(FranjaLuzServicio)
                    .filter(FranjaLuzServicio.id_horario == horario.id_horario)
                    .all()
                ) 
            else :
                 franjas_servicio = (
                    db.session.query(FranjaLuzServicio)
                    .filter(FranjaLuzServicio.id_franja == id_franja)
                    .all()
                )
                
           
        else: 
            franjas_servicio = None
           


        datos_franjas_servicio = []
        if franjas_servicio== None:
            datos_franjas_servicio = None
        else:
            if horario:


                
        
                franjas_filtradas = [
                franja for franja in franjas_servicio
                if franja.id_horario == horario.id_horario
                ]

                franjas_ordenadas = sorted(
                    franjas_filtradas,
                    key=lambda f: hora_referencia(f.hora_inicio, hora_cambio_ciclo)
                )

                datos_franjas_servicio = [{
                    'id_horario': f.id_horario,
                    'id_franja': f.id_franja,
                    'hora_inicio_iluminacion': f.hora_inicio.strftime('%H:%M'),
                    'hora_fin_iluminacion': f.hora_fin.strftime('%H:%M')
                } for f in franjas_ordenadas]
                    


                access_token = session.get('access_token')  # ✅ Recuperas el token desde la sesión

                if not access_token:
                        # Manejo de error si no hay token en sesión
                        return "Token no encontrado en sesión", 401


                        
                response = make_response(render_template(
                     'club_timetable.html',
                    horario=horario,
                    nombre='',
                    horarios=horarios,
                    pid=horario.pid,
                    project_name=project_name,
                    datos_franjas_servicio=datos_franjas_servicio
                ))

                    # 🔐 Guardar el token como cookie segura
                set_access_cookies(response, access_token)

                return response



            
            else : 
                datos_franjas_servicio = None
                
                access_token = session.get('access_token')  # ✅ Recuperas el token desde la sesión

                if not access_token:
                        # Manejo de error si no hay token en sesión
                        return "Token no encontrado en sesión", 401


                        
                response = make_response(render_template(
                    'club_timetable.html',
                    horario=horario,
                    nombre='',
                    horarios=horarios,
                    pid=horario.pid,
                    project_name=project_name,
                    datos_franjas_servicio=datos_franjas_servicio
                ))

                    # 🔐 Guardar el token como cookie segura
                set_access_cookies(response, access_token)

                return response
                




        datos_franjas_servicio = None
                
        access_token = session.get('access_token')  # ✅ Recuperas el token desde la sesión

        if not access_token:
                # Manejo de error si no hay token en sesión
                return "Token no encontrado en sesión", 401


                
        response = make_response(render_template(
            'club_timetable.html',
            horario=horario,
            nombre='',
            horarios=horarios,
            pid=horario.pid,
            project_name=project_name,
            datos_franjas_servicio=datos_franjas_servicio
        ))

            # 🔐 Guardar el token como cookie segura
        set_access_cookies(response, access_token)

        return response



                
       
    


        

    if request.method == 'POST':
       
        usar_iluminacion_servicio = 'iluminacion_servicio' in request.form
        if(horario.nombre != "default"):
            horario.nombre = request.form['nombre_personalizado']
       
            
        horario.iluminacion_servicio = usar_iluminacion_servicio

        horario.hora_inicio = request.form['hora_inicio']
       
       
        horario.hora_fin= request.form['hora_fin']
        

        hora_inicio= normalizar_hora_hhmm(horario.hora_inicio)
        hora_fin= normalizar_hora_hhmm(horario.hora_fin)
        errores_horario = validar_horario_reservas(hora_inicio, hora_fin)
        horario.hora_inicio =datetime.strptime(hora_inicio, "%H:%M").time()
        horario.hora_fin =datetime.strptime(hora_fin, "%H:%M").time()
         

            
        if (errores_horario) :
            for e in errores_horario:
                flash(e, 'error')
            
        else:        
                
            try :
                if usar_iluminacion_servicio :
                    hora_ini_ilum_servicio = request.form['hora_inicio_iluminacion']
                    hora_fin_ilum_servicio =request.form['hora_fin_iluminacion']
                    if hora_ini_ilum_servicio and hora_fin_ilum_servicio:
                        errores_franja = validar_franja_horaria(
                            hora_ini_ilum_servicio,
                            hora_fin_ilum_servicio,
                            id_franja=None
                        )
                        print ("errores_franja", errores_franja)
                        if errores_franja:
                            print("⚠️ Errores en la franja de iluminación:", errores_franja)
                            for e in errores_franja:
                                flash(e, 'error')
                            db.session.rollback()

                        else:

                            if not horario.franjas_luz:
                                print("✅ No hay franjas de luz existentes, creando una nueva.")
                                nueva_franja = FranjaLuzServicio(
                                    id_horario=horario.id_horario,
                                    hora_inicio=hora_ini_ilum_servicio,
                                    hora_fin=hora_fin_ilum_servicio
                                )
                                db.session.add(nueva_franja)
                                db.session.commit()
                                print("✅ Se ha creado una nueva franja:", nueva_franja)
                                flash('Se ha creado una nueva franja de Iluminación de servicio exitosamente.', 'success')

                            else :
                                print("✅ Actualizando la franja de luz existente.")
                                franja_existente = horario.franjas_luz[0]  # suponiendo que hay solo una franja asociada
                                franja_existente.hora_inicio = hora_ini_ilum_servicio
                                franja_existente.hora_fin = hora_fin_ilum_servicio
                                flash('Franja de Iluminación de servicio actualizada exitosamente.', 'success')          
                                db.session.commit()
                                
                    else:
                        if (not hora_ini_ilum_servicio and not hora_fin_ilum_servicio):
                            db.session.commit()
                            flash('Horario actualizado exitosamente.', 'success')

                        
                        else :
                            print("⚠️ Horas de iluminación incompletas — no se creó franja.")
                            flash ('Horas de iluminación incompletas — no se creó franja.', 'warning')
                            db.session.rollback()

                else:
                    if(horario.franjas_luz):
                        # Si se desmarca el checkbox, borrar las franjas existentes
                        for f in horario.franjas_luz:
                            db.session.delete(f)
                            db.session.commit()
                        print("🗑️ Franjas eliminadas porque se desactivó la iluminación")
                        flash('Franjas eliminadas porque se desactivó la iluminación de servicio.', 'success')
                    else :
                        db.session.commit()
                        flash('Horario actualizado exitosamente.', 'success')

                

            except IntegrityError as e:
                db.session.rollback()
                flash("Ya existe un horario con ese nombre.", 'error')

            
            

        horarios = Horario.query.filter_by(pid=horario.pid).all()

        franjas_servicio = (
            db.session.query(FranjaLuzServicio)
            .join(Horario)
            .filter(Horario.pid == horario.pid)
            .options(joinedload(FranjaLuzServicio.horario))  # para acceder luego a horario.nombre, etc.
            .all()
            )

        datos_franjas_servicio = []
        if horario:
            
            franjas_filtradas = [
            franja for franja in franjas_servicio
            if franja.id_horario == horario.id_horario
        ]

        franjas_ordenadas = sorted(
            franjas_filtradas,
            key=lambda f: hora_referencia(f.hora_inicio, hora_cambio_ciclo)
        )

        datos_franjas_servicio = [{
            'id_horario': f.id_horario,
            'id_franja': f.id_franja,
            'hora_inicio_iluminacion': f.hora_inicio.strftime('%H:%M'),
            'hora_fin_iluminacion': f.hora_fin.strftime('%H:%M')
        } for f in franjas_ordenadas]
                    



        datos_franjas_servicio = None
                
        access_token = session.get('access_token')  # ✅ Recuperas el token desde la sesión

        if not access_token:
                # Manejo de error si no hay token en sesión
                return "Token no encontrado en sesión", 401


                
        response = make_response(render_template(
            'club_timetable.html',
            horario=horario,
            nombre='',
            horarios=horarios,
            pid=horario.pid,
            project_name=project_name,
            datos_franjas_servicio=datos_franjas_servicio
        ))

            # 🔐 Guardar el token como cookie segura
        set_access_cookies(response, access_token)

        return response

        
        



                
            
           





        
        


@application.route('/eliminar_horario/<int:id_horario>', methods=['GET', 'POST'])

def eliminar_horario(id_horario):

    
    if request.method == 'GET':

        pid = session.get('pid')
       

    else :
        horario = Horario.query.get_or_404(id_horario)
        pid= horario.pid
        
        
            
    
        try:


            # Verificar si hay franjas asociadas al horario
            franjas = FranjaLuzServicio.query.filter_by(id_horario=horario.id_horario).all()

            if franjas:
                for franja in franjas:
                    db.session.delete(franja)
            db.session.delete(horario)
            db.session.commit()
            flash('Horario eliminado exitosamente.', 'success')
        except IntegrityError as e:
            db.session.rollback()
            if e.orig.args[0] == 1451:
                flash('No se puede eliminar el horario porque está asignado. Debe eliminar antes la asignación para poder borrarlo', 'error')
            else:
                flash(f'Error de integridad: {e.orig}', 'error')

        except Exception as e:
            db.session.rollback()
            flash(f'Error inesperado al eliminar el horario: {e}', 'error')

    project = Project.query.filter_by(pid=pid).first()
    project_name = project.name if project else "Proyecto no encontrado"
        
    horario= None

    horarios = Horario.query.filter_by(pid=pid).order_by(
        case(
            (Horario.nombre == "default", 0),
            else_=1
        ),
        asc(Horario.nombre)
    ).all()

    franjas_servicio = (
            db.session.query(FranjaLuzServicio)
            .join(Horario)
            .filter(Horario.pid == pid)
            .options(joinedload(FranjaLuzServicio.horario))  # para acceder luego a horario.nombre, etc.
            .all()
        )

    datos_franjas_servicio = []
    if horario:
        
        franjas_filtradas = [
            franja for franja in franjas_servicio
            if franja.id_horario == horario.id_horario
        ]

        franjas_ordenadas = sorted(
            franjas_filtradas,
            key=lambda f: hora_referencia(f.hora_inicio, hora_cambio_ciclo)
        )

        datos_franjas_servicio = [{
            'id_horario': f.id_horario,
            'id_franja': f.id_franja,
            'hora_inicio_iluminacion': f.hora_inicio.strftime('%H:%M'),
            'hora_fin_iluminacion': f.hora_fin.strftime('%H:%M')
        } for f in franjas_ordenadas]


    access_token = session.get('access_token')  # ✅ Recuperas el token desde la sesión

    if not access_token:
            # Manejo de error si no hay token en sesión
            return "Token no encontrado en sesión", 401


            
    response = make_response(render_template(
        'club_timetable.html',
        horario=horario,
        horarios=horarios,
        nombre='',
        pid=pid,
        project_name=project_name,
        datos_franjas_servicio=datos_franjas_servicio
    ))

        # 🔐 Guardar el token como cookie segura
    set_access_cookies(response, access_token)

    return response

    


@application.route('/eliminar_franja/<int:id_franja>',methods=['GET', 'POST'])

def eliminar_franja(id_franja):

    if request.method == 'GET':

        pid = session.get('pid')
        id_horario = session.get('franja_id_horario')
        if not id_horario:
            flash('No se pudo encontrar el horario asociado a la franja.', 'error')
            return redirect(url_for('club_timetable', pid=pid))
        else:
            horario = Horario.query.get_or_404(id_horario)
            print("id_horario", id_horario)

    else: 

        franja = FranjaLuzServicio.query.filter_by(id_franja=id_franja).first()
        horario = Horario.query.get_or_404(franja.id_horario)
        pid = horario.pid
        session['franja_id_horario'] = franja.id_horario      # Guardar el pid en la sesión

        try:
            db.session.delete(franja)
            db.session.commit()

            # 🔍 Verificar si ya no quedan más franjas para ese horario
            franjas_restantes = FranjaLuzServicio.query.filter_by(id_horario=horario.id_horario).count()
            
            if franjas_restantes == 0:
                horario.iluminacion_servicio = False
                db.session.commit()  # Guardar el cambio en horario

            flash('Franja horaria de Iluminación de servicio eliminada exitosamente.', 'success')

        except Exception as e:
            db.session.rollback()
            flash('Error al eliminar la franja horaria.', 'error')


    project = Project.query.filter_by(pid=pid).first()
    project_name = project.name if project else "Proyecto no encontrado"  
    horarios = Horario.query.filter_by(pid=pid).order_by(
        case(
            (Horario.nombre == "default", 0),
            else_=1
        ),
        asc(Horario.nombre)
    ).all()

    franjas_servicio = (
            db.session.query(FranjaLuzServicio)
            .join(Horario)
            .filter(Horario.pid == pid)
            .options(joinedload(FranjaLuzServicio.horario))  # para acceder luego a horario.nombre, etc.
            .all()
        )

    datos_franjas_servicio = []
    if horario:
        
        franjas_filtradas = [
            franja for franja in franjas_servicio
            if franja.id_horario == horario.id_horario
        ]

        franjas_ordenadas = sorted(
            franjas_filtradas,
            key=lambda f: hora_referencia(f.hora_inicio, hora_cambio_ciclo)
        )

        datos_franjas_servicio = [{
            'id_horario': f.id_horario,
            'id_franja': f.id_franja,
            'hora_inicio_iluminacion': f.hora_inicio.strftime('%H:%M'),
            'hora_fin_iluminacion': f.hora_fin.strftime('%H:%M')
        } for f in franjas_ordenadas]



    access_token = session.get('access_token')  # ✅ Recuperas el token desde la sesión

    if not access_token:
            # Manejo de error si no hay token en sesión
            return "Token no encontrado en sesión", 401


            
    response = make_response(render_template(
        'club_timetable.html',
        horario=horario,
        horarios=horarios,
        pid=pid,
        project_name=project_name,
        datos_franjas_servicio=datos_franjas_servicio
    ))

        # 🔐 Guardar el token como cookie segura
    set_access_cookies(response, access_token)

    return response

  





   




@application.route('/peticion_franjas_horarias_iluminacion_servicio/<int:id_horario>', methods=['GET'])

def peticion_franjas_horarias_iluminacion_servicio(id_horario):

    

    horario = Horario.query.get_or_404(id_horario)
    pid= horario.pid
    project = Project.query.filter_by(pid=horario.pid).first()
    project_name = project.name if project else "Proyecto no encontrado"
    horarios = Horario.query.filter_by(pid=pid).order_by(
        case(
            (Horario.nombre == "default", 0),
            else_=1
        ),
        asc(Horario.nombre)
    ).all()

    franjas_servicio = (
            db.session.query(FranjaLuzServicio)
            .join(Horario)
            .filter(Horario.pid == pid)
            .options(joinedload(FranjaLuzServicio.horario))  # para acceder luego a horario.nombre, etc.
            .all()
        )
    datos_franjas_servicio = []
    if franjas_servicio== None:
        datos_franjas_servicio = None
    else :  
        franjas_filtradas = [
            franja for franja in franjas_servicio
            if franja.id_horario == horario.id_horario
        ]

        franjas_ordenadas = sorted(
            franjas_filtradas,
            key=lambda f: hora_referencia(f.hora_inicio,hora_cambio_ciclo)
        )

        datos_franjas_servicio = [{
            'id_horario': f.id_horario,
            'id_franja': f.id_franja,
            'hora_inicio_iluminacion': f.hora_inicio.strftime('%H:%M'),
            'hora_fin_iluminacion': f.hora_fin.strftime('%H:%M')
        } for f in franjas_ordenadas]

                    
            
    access_token = session.get('access_token')  # ✅ Recuperas el token desde la sesión

    if not access_token:
            # Manejo de error si no hay token en sesión
            return "Token no encontrado en sesión", 401


            
    response = make_response(render_template(
        'club_timetable.html',
        horario=horario,
        horarios=horarios,
        nombre='',
        pid=pid,
        project_name=project_name,
        datos_franjas_servicio=datos_franjas_servicio
    ))

        # 🔐 Guardar el token como cookie segura
    set_access_cookies(response, access_token)

    return response    

    
   
@application.route('/añadir_franja_servicio/<int:id_horario>', methods=['GET'])

def añadir_franja_servicio(id_horario):

    hora_inicio = request.args.get('hora_inicio')
    hora_fin = request.args.get('hora_fin')

   
    if hora_inicio and hora_fin:
        errores_franja = validar_franja_horaria(
            hora_inicio,
            hora_fin,
            id_franja=None
        )
        print ("errores_franja", errores_franja)
        if errores_franja:
            print("⚠️ Errores en la franja de iluminación:", errores_franja)
            for e in errores_franja:
                flash(e, 'error')
            db.session.rollback()

        else :
    

            # Crear nueva franja
            nueva_franja = FranjaLuzServicio(
                id_horario=id_horario,  # ID del horario relacionado
                hora_inicio=hora_inicio,  # 08:00 AM
                hora_fin=hora_fin     # 10:00 AM
            )

        
            try:
            
                # Añadir a la sesión y confirmar
                
                db.session.add(nueva_franja)
                db.session.commit()


                

                flash('Franja horaria de Iluminación de servicio añadida exitosamente.', 'success')

            except Exception as e:
                db.session.rollback()
                flash('Error al añadir la franja horaria.', 'error')




    else :
        flash('Por favor, proporciona ambos campos validos', 'error')

    horario = Horario.query.get_or_404(id_horario)
    pid= horario.pid
    project = Project.query.filter_by(pid=horario.pid).first()
    project_name = project.name if project else "Proyecto no encontrado"
    horarios = Horario.query.filter_by(pid=pid).order_by(
        case(
            (Horario.nombre == "default", 0),
            else_=1
        ),
        asc(Horario.nombre)
    ).all()

    franjas_servicio = (
            db.session.query(FranjaLuzServicio)
            .join(Horario)
            .filter(Horario.pid == pid)
            .options(joinedload(FranjaLuzServicio.horario))  # para acceder luego a horario.nombre, etc.
            .all()
        )
    
    datos_franjas_servicio = []
    
    
    if franjas_servicio== None:
        datos_franjas_servicio = None
    else :  
        franjas_filtradas = [
            franja for franja in franjas_servicio
            if franja.id_horario == horario.id_horario
        ]

        franjas_ordenadas = sorted(
            franjas_filtradas,
            key=lambda f: hora_referencia(f.hora_inicio, hora_cambio_ciclo)
        )

        datos_franjas_servicio = [{
            'id_horario': f.id_horario,
            'id_franja': f.id_franja,
            'hora_inicio_iluminacion': f.hora_inicio.strftime('%H:%M'),
            'hora_fin_iluminacion': f.hora_fin.strftime('%H:%M')
        } for f in franjas_ordenadas]



    access_token = session.get('access_token')  # ✅ Recuperas el token desde la sesión

    if not access_token:
            # Manejo de error si no hay token en sesión
            return "Token no encontrado en sesión", 401


            
    response = make_response(render_template(
        'club_timetable.html',
        horario=horario,
        horarios=horarios,
        nombre='',
        pid=pid,
        project_name=project_name,
        datos_franjas_servicio=datos_franjas_servicio
    ))

        # 🔐 Guardar el token como cookie segura
    set_access_cookies(response, access_token)

    return response    




   
    
@application.route('/editar_franja_servicio/<int:id_franja>', methods=['GET'])

def editar_franja_servicio(id_franja):

    hora_inicio = request.args.get('hora_inicio_iluminacion')
    hora_fin = request.args.get('hora_fin_iluminacion')
    #id_horario = request.args.get('id_horario')
    
   
    

    if hora_inicio and hora_fin:
        errores_franja = validar_franja_horaria(
            hora_inicio,
            hora_fin,
            id_franja=id_franja
        )
        
        if errores_franja:
            print("⚠️ Errores en la franja de iluminación:", errores_franja)
            for e in errores_franja:
                flash(e, 'error')
            db.session.rollback()

        else :

            franja = FranjaLuzServicio.query.filter_by(id_franja=id_franja).first()
            if not franja:
                return jsonify({'error': 'Franja no encontrada'}), 404
          

            else:
                # Actualizar la franja existente
                franja.hora_inicio = hora_inicio
                franja.hora_fin = hora_fin

                try:
            
                # Añadir a la sesión y confirmar
                
                    db.session.commit()
                    flash('Franja horaria de Iluminación de servicio actualizada exitosamente.', 'success')

                except Exception as e:
                    db.session.rollback()
                    flash('Error al añadir editar la franja horaria.', 'error')

    else :
        flash('Por favor, proporciona ambos campos validos', 'error')   

            

    horario = Horario.query.get_or_404(franja.id_horario)
    pid= horario.pid
    project = Project.query.filter_by(pid=horario.pid).first()
    project_name = project.name if project else "Proyecto no encontrado"
    horarios = Horario.query.filter_by(pid=pid).order_by(
        case(
            (Horario.nombre == "default", 0),
            else_=1
        ),
        asc(Horario.nombre)
    ).all()

    franjas_servicio = (
            db.session.query(FranjaLuzServicio)
            .join(Horario)
            .filter(Horario.pid == pid)
            .options(joinedload(FranjaLuzServicio.horario))  # para acceder luego a horario.nombre, etc.
            .all()
        )
    
    datos_franjas_servicio = []
    

    if franjas_servicio== None:
        datos_franjas_servicio = None
    else :  
        


        franjas_filtradas = [
            franja for franja in franjas_servicio
            if franja.id_horario == horario.id_horario
        ]

        franjas_ordenadas = sorted(
            franjas_filtradas,
            key=lambda f: hora_referencia(f.hora_inicio, hora_cambio_ciclo)
        )

        datos_franjas_servicio = [{
            'id_horario': f.id_horario,
            'id_franja': f.id_franja,
            'hora_inicio_iluminacion': f.hora_inicio.strftime('%H:%M'),
            'hora_fin_iluminacion': f.hora_fin.strftime('%H:%M')
        } for f in franjas_ordenadas]


    access_token = session.get('access_token')  # ✅ Recuperas el token desde la sesión

    if not access_token:
            # Manejo de error si no hay token en sesión
            return "Token no encontrado en sesión", 401


            
    response = make_response(render_template(
        'club_timetable.html',
        horario=horario,
        horarios=horarios,
        nombre='',
        pid=pid,
        project_name=project_name,
        datos_franjas_servicio=datos_franjas_servicio
    ))

        # 🔐 Guardar el token como cookie segura
    set_access_cookies(response, access_token)

    return response    

            



@application.route('/schedule_assignment', methods=['GET', 'POST'])

def schedule_assignment():

    pid = session.get('pid')
    # Lógica para manejar el pid
    project_name = session.get('project_name')
    s_reservas = request.args.get('s_reservas')

   



   

   

    

    # Consulta que excluye el horario con nombre "Básico o por defecto"
    horarios = Horario.query.filter(
        and_(
            Horario.pid == pid,
            Horario.nombre != "default"
        )
    ).all()


    asignaciones_mensuales = db.session.query(
        AsignacionMensual,
        Horario.nombre
    ).join(
        Horario, AsignacionMensual.id_horario == Horario.id_horario
    ).filter(
        AsignacionMensual.pid == pid
    ).all()

    meses_asignados = [asignacion.mes for asignacion, _ in asignaciones_mensuales]

    asignaciones_dias_semana= db.session.query(
        AsignacionSemanal,
        Horario.nombre
    ).join(
        Horario, AsignacionSemanal.id_horario == Horario.id_horario
    ).filter(
        AsignacionSemanal.pid == pid
    ).all()

    dias_asignados = [asignacion.dia_semana for asignacion, _ in asignaciones_dias_semana]

    hoy = date.today()
    fin = hoy.replace(year=hoy.year + 1)

    asignaciones_dias_year = AsignacionDiaria.query.filter(
        AsignacionDiaria.pid == pid,
        AsignacionDiaria.fecha >= hoy,
        AsignacionDiaria.fecha < fin
    ).all()

    dias_year_asignados = [asig.fecha.isoformat() for asig in asignaciones_dias_year]

    print ("asignaciones year", asignaciones_dias_year)
    print ("dias_year_asignados",dias_year_asignados)
    
    
    return render_template(
        "schedule_assignment.html",
        asignaciones_mensuales=asignaciones_mensuales,
        asignaciones_dias_semana = asignaciones_dias_semana,
        asignaciones_dias_year= asignaciones_dias_year,
        meses_asignados=meses_asignados,
        dias_asignados=dias_asignados,
        dias_year_asignados=dias_year_asignados,
        pid=pid,
        project_name=project_name,
        s_reservas = s_reservas,
        horarios=horarios,
        locale= get_locale()  # Asegúrate de que get_locale() esté definido en tu aplicación
        
    )






@application.route('/eliminar_asignacion_dias_semana/<int:id>', methods=['GET', 'POST'])


def eliminar_asignacion_dias_semana(id):
    pid = session.get('pid')
    if request.method == 'POST':
        asignacion = AsignacionSemanal.query.get_or_404(id)
        project = Project.query.filter_by(pid=pid).first()
        project_name = project.name if project else "Proyecto no encontrado"

        print("Eliminando asignación mensual con ID:", id)


        try:
            db.session.delete(asignacion)
            db.session.commit()

            

            flash('Asignación mensual eliminada exitosamente.', 'success')

        except Exception as e:
            db.session.rollback()
            flash('Error al eliminar asignación mensual.', 'error')

        
    horarios = Horario.query.filter(
            and_(
                Horario.pid == pid,
                Horario.nombre != "default"
            )
        ).all()

        
    project = Project.query.filter_by(pid=pid).first()
    project_name = project.name if project else "Proyecto no encontrado"

    asignaciones_dias_semana = db.session.query(
            AsignacionSemanal,
            Horario.nombre
        ).join(
            Horario, AsignacionSemanal.id_horario == Horario.id_horario
        ).filter(
            AsignacionSemanal.pid == pid
        ).all()

       
    dias_asignados = [asignacion.dia_semana for asignacion, _ in asignaciones_dias_semana]
    asignaciones_mensuales = db.session.query(
            AsignacionMensual,
            Horario.nombre
        ).join(
            Horario, AsignacionMensual.id_horario == Horario.id_horario
        ).filter(
            AsignacionMensual.pid == pid
        ).all()

    meses_asignados = [asignacion.mes for asignacion, _ in asignaciones_mensuales]

        
        
    hoy = date.today()
    fin = hoy.replace(year=hoy.year + 1)

    asignaciones_dias_year = AsignacionDiaria.query.filter(
        AsignacionDiaria.pid == pid,
        AsignacionDiaria.fecha >= hoy,
        AsignacionDiaria.fecha < fin
    ).all()

    dias_year_asignados = [asig.fecha.isoformat() for asig in asignaciones_dias_year]


    
    
    return render_template(
        "schedule_assignment.html",
        asignaciones_mensuales=asignaciones_mensuales,
        asignaciones_dias_semana = asignaciones_dias_semana,
        asignaciones_dias_year= asignaciones_dias_year,
        meses_asignados=meses_asignados,
        dias_asignados=dias_asignados,
        dias_year_asignados=dias_year_asignados,
        pid=pid,
        project_name=project_name,
        horarios=horarios,
        locale = get_locale()  # Asegúrate de que get_locale() esté definido en tu aplicación
        
    )



@application.route('/eliminar_asignacion_dia_anio', methods=[ 'POST'])


def eliminar_asignacion_dia_anio():
    if request.method == 'POST':
        pid = session.get('pid')
        data = request.get_json()
        fecha_str = data.get('fecha')
        if not fecha_str or not pid:
            return jsonify({'error': 'Faltan parámetros'}), 400
        
        try:
            # Convertir string a objeto date
            fecha = datetime.strptime(fecha_str, '%Y-%m-%d').date()

            print ("Eliminado fecha", fecha)

            # Buscar la fila a eliminar
            asignacion = AsignacionDiaria.query.filter_by(pid=pid, fecha=fecha).first()

            if not asignacion:
                return jsonify({'error': 'Asignación no encontrada'}), 404

            # Eliminar y confirmar
            db.session.delete(asignacion)
            db.session.commit()
            print ("asignacion mensual eliminada")

            flash('Asignación mensual eliminada exitosamente.', 'success')
        except Exception as e:
            db.session.rollback()     
            flash('Error al eliminar asignación.', 'error')
            print 

        
    horarios = Horario.query.filter(
            and_(
                Horario.pid == pid,
                Horario.nombre != "default"
            )
        ).all()

        
    project = Project.query.filter_by(pid=pid).first()
    project_name = project.name if project else "Proyecto no encontrado"

    asignaciones_dias_semana = db.session.query(
            AsignacionSemanal,
            Horario.nombre
        ).join(
            Horario, AsignacionSemanal.id_horario == Horario.id_horario
        ).filter(
            AsignacionSemanal.pid == pid
        ).all()

       
    dias_asignados = [asignacion.dia_semana for asignacion, _ in asignaciones_dias_semana]
    asignaciones_mensuales = db.session.query(
            AsignacionMensual,
            Horario.nombre
        ).join(
            Horario, AsignacionMensual.id_horario == Horario.id_horario
        ).filter(
            AsignacionMensual.pid == pid
        ).all()

    meses_asignados = [asignacion.mes for asignacion, _ in asignaciones_mensuales]

        
        
    hoy = date.today()
    fin = hoy.replace(year=hoy.year + 1)

    asignaciones_dias_year = AsignacionDiaria.query.filter(
        AsignacionDiaria.pid == pid,
        AsignacionDiaria.fecha >= hoy,
        AsignacionDiaria.fecha < fin
    ).all()

    dias_year_asignados = [asig.fecha.isoformat() for asig in asignaciones_dias_year]

    
    html_actualizado = render_template("schedule_assignment.html",
            asignaciones_mensuales=asignaciones_mensuales,
            asignaciones_dias_semana = asignaciones_dias_semana,
            asignaciones_dias_year= asignaciones_dias_year,
            meses_asignados=meses_asignados,
            dias_asignados=dias_asignados,
            dias_year_asignados=dias_year_asignados,
            pid=pid,
            project_name=project_name,
            horarios=horarios,
            locale= get_locale()  # Asegúrate de que get_locale() esté definido en tu aplicación
        )
   
    return jsonify({
        'message': 'Asignación eliminada correctamente',
        'html': html_actualizado
    }),200


    
    
    








@application.route('/eliminar_asignacion_mes/<int:id>', methods=['GET', 'POST'])


def eliminar_asignacion_mes(id):

    if request.method == 'GET':

        pid = session.get('pid')
        
        
    else:

        asignacion = AsignacionMensual.query.get_or_404(id)
        pid = asignacion.pid
        project = Project.query.filter_by(pid=pid).first()
        project_name = project.name if project else "Proyecto no encontrado"

        print("Eliminando asignación mensual con ID:", id)


        try:
            db.session.delete(asignacion)
            db.session.commit()

            

            flash('Asignación mensual eliminada exitosamente.', 'success')

        except Exception as e:
            db.session.rollback()
            flash('Error al eliminar asignación mensual.', 'error')

        
    horarios = Horario.query.filter(
            and_(
                Horario.pid == pid,
                Horario.nombre != "default"
            )
        ).all()

        
    project = Project.query.filter_by(pid=pid).first()
    project_name = project.name if project else "Proyecto no encontrado"

    asignaciones_mensuales = db.session.query(
            AsignacionMensual,
            Horario.nombre
        ).join(
            Horario, AsignacionMensual.id_horario == Horario.id_horario
        ).filter(
            AsignacionMensual.pid == pid
        ).all()

    meses_asignados = [asignacion.mes for asignacion, _ in asignaciones_mensuales]
    asignaciones_dias_semana = db.session.query(
            AsignacionSemanal,
            Horario.nombre
        ).join(
            Horario, AsignacionSemanal.id_horario == Horario.id_horario
        ).filter(
            AsignacionSemanal.pid == pid
        ).all()

       
    dias_asignados = [asignacion.dia_semana for asignacion, _ in asignaciones_dias_semana]

        
        
    hoy = date.today()
    fin = hoy.replace(year=hoy.year + 1)

    asignaciones_dias_year = AsignacionDiaria.query.filter(
        AsignacionDiaria.pid == pid,
        AsignacionDiaria.fecha >= hoy,
        AsignacionDiaria.fecha < fin
    ).all()

    dias_year_asignados = [asig.fecha.isoformat() for asig in asignaciones_dias_year]


    
    
    return render_template(
        "schedule_assignment.html",
        asignaciones_mensuales=asignaciones_mensuales,
        asignaciones_dias_semana = asignaciones_dias_semana,
        asignaciones_dias_year= asignaciones_dias_year,
        meses_asignados=meses_asignados,
        dias_asignados=dias_asignados,
        dias_year_asignados=dias_year_asignados,
        pid=pid,
        project_name=project_name,
        horarios=horarios,
        locale= get_locale()  # Asegúrate de que get_locale() esté definido en tu aplicación
        
    )


    

@application.route('/editar_asignacion_mensual', methods=['POST'])


def editar_asignacion_mensual():

    if request.method == 'POST':

        try:
            data = request.get_json()
            meses = data.get('meses', [])
            horario_id = data.get('horario_id')
            anio_aplicacion = data.get('anio_aplicacion')
            
            pid = session.get('pid')

            print("PID recibido:", pid)

            # Información adicional del proyecto (opcional)
            project = Project.query.filter_by(pid=pid).first()
            
            print("Meses seleccionados:", meses)
            print("horario_id:", horario_id)
            print("anio_aplicacion:", anio_aplicacion)

            # Determinar el año de asignación
            anio_actual = datetime.now().year if anio_aplicacion == 'actual' else None

            # Crear las asignaciones (evitando duplicados)
            creados = 0
            for mes in meses:
                # Verificar si ya existe esa asignación
                asignacion_existente = AsignacionMensual.query.filter_by(
                    pid=pid, mes=mes, anio=anio_actual
                ).first()

                if not asignacion_existente:
                    nueva = AsignacionMensual(
                        pid=pid,
                        mes=mes,
                        anio=anio_actual,
                        id_horario=horario_id
                    )
                    db.session.add(nueva)
                    creados += 1

            db.session.commit()
            return jsonify({
                "status": "ok",
                "mensaje": f"{creados} asignación(es) creada(s) correctamente."
            })

        except Exception as e:
            db.session.rollback()
        return jsonify({
            "status": "error",
            "mensaje": f"Error al procesar asignaciones: {str(e)}"
        }), 500
    else :
        flash('Método no permitido', 'error')
        return redirect(url_for('schedule_assignment'))




@application.route('/editar_asignacion_semanal', methods=['POST'])
def editar_asignacion_semanal():

    if request.method == 'POST':

        try:
            data = request.get_json()
            dias = data.get('dias', [])
            horario_id = data.get('horario_id')
                       
            print ("DIAS", dias)
            pid = session.get('pid')

            print("PID recibido:", pid)

            # Información adicional del proyecto (opcional)
            project = Project.query.filter_by(pid=pid).first()
            
            print("Dias seleccionados:", dias)
            print("horario_id:", horario_id)
           
           

           
            # Crear las asignaciones (evitando duplicados)
            creados = 0
            for dia in dias:
                # Verificar si ya existe esa asignación
                asignacion_existente = AsignacionSemanal.query.filter_by(
                    pid=pid, dia_semana=dia
                ).first()

                if not asignacion_existente:
                    nueva = AsignacionSemanal(
                        pid=pid,
                        dia_semana=dia,
                        id_horario=horario_id
                    )
                    db.session.add(nueva)
                    creados += 1

            db.session.commit()
            return jsonify({
                "status": "ok",
                "mensaje": f"{creados} asignación(es) creada(s) correctamente."
            })

        except Exception as e:
            return jsonify({
                "status": "error",
                "mensaje": f"Error al procesar asignaciones: {str(e)}"
            }), 500
        




    else :
        flash('Método no permitido', 'error')
        return redirect(url_for('schedule_assignment'))





@application.route('/editar_asignacion_anual', methods=['POST'])
def editar_asignacion_anual():

    if request.method == 'POST':

        try:
            data = request.get_json()
            dias = data.get('dias', [])
            horario_id = data.get('horario_id')
                       
            print ("DIAS", dias)
            pid = session.get('pid')

            print("PID recibido:", pid)

            # Información adicional del proyecto (opcional)
            project = Project.query.filter_by(pid=pid).first()
            
            print("Dias seleccionados:", dias)
            print("horario_id:", horario_id)
           
           

           
            # Crear las asignaciones (evitando duplicados)
            creados = 0
            for dia in dias:
                # Verificar si ya existe esa asignación
                asignacion_existente = AsignacionDiaria.query.filter_by(
                    pid=pid, fecha=dia
                ).first()

                if not asignacion_existente:
                    nueva = AsignacionDiaria(
                        pid=pid,
                        fecha=dia,
                        id_horario=horario_id
                    )
                    db.session.add(nueva)
                    creados += 1

            db.session.commit()
            return jsonify({
                "status": "ok",
                "mensaje": f"{creados} asignación(es) creada(s) correctamente."
            })

        except Exception as e:
            return jsonify({
                "status": "error",
                "mensaje": f"Error al procesar asignaciones: {str(e)}"
            }), 500
        




    else :
        flash('Método no permitido', 'error')
        return redirect(url_for('schedule_assignment'))


        
   

@application.route('/display_calendar', methods=['GET', 'POST'])

def display_calendar():

    pid = session.get('pid')
    # Lógica para manejar el pid
    project_name = session.get('project_name')
    
    # Obtener parámetros desde la URL
    mes_str = request.args.get('mes')
    anio_str = request.args.get('anio')
    s_reservas = request.args.get('s_reservas')

    # Convertir o usar mes/año actuales
    try:
        mes = int(mes_str) if mes_str is not None else date.today().month
    except ValueError:
        mes = date.today().month

    try:
        anio = int(anio_str) if anio_str is not None else date.today().year
    except ValueError:
        anio = date.today().year
    calendario = obtener_resumen_horarios_mes(pid, anio, mes)

    print ("Mes:", mes, "Año:", anio   )

    
    
    
    return render_template(
        "display_calendar.html",
        pid=pid,
        project_name=project_name,
        calendario=calendario,
        mes=mes,
        s_reservas = s_reservas,
        anio=anio,
        locale=get_locale() 
    )



@application.route('/bancos', methods=['GET', 'POST'])

def bancos():


    client_id = "16524b6a76894d898b82211debd47a07"
    client_secret = "97e133b452a64650adf136b0ff11e0fb"

    code = "ccc84d5bc122446c944eed172f4ce9e1"  # el que viene en la URL
    redirect_uri = "http://localhost:3000/callback"  # EXACTAMENTE el mismo que usaste en Tink Link

    status, user_access_token = get_access_tink_token(client_id, client_secret, code, redirect_uri)

    print("USER ACCESS TOKEN:", user_access_token)

    
   
  
    link = crear_enlace_autenticacion_tink(client_id)
    print("Abre este enlace en el navegador:")
    print(link)

    
    accounts = obtener_cuentas(user_access_token)
    if accounts:
        account_id = accounts[0]["id"]
        transacciones = obtener_transacciones(user_access_token, account_id)

    return render_template("playtomic_configuration.html")


@application.route('/courts_configuration', methods=['GET', 'POST'])

def courts_configuration():
    pid = session.get('pid')
    # Lógica para manejar el pid
    project_name = session.get('project_name')
    s_reservas = request.args.get('s_reservas')
    uid = session.get('uid')
    pistas_hytronik = []
    pistas_bd=[]
    pistas = []
    obtener_pistas_bd(pid, pistas_bd)
    if len (pistas_bd) != 0:
       
        for pista in pistas_bd:
            print ("pista", pista )
           
            if not pista.pista_d:
                tipo_iluminacion = _("Individual")
                pista_d = ""
            else:
                tipo_iluminacion = _("Combinada")
                pista_d = pista.pista_d

            pista_dict = {
                "pista_ht": pista.pista_ht,
                "tipo_iluminacion": tipo_iluminacion,
                "pista_d": pista_d,
                "light_id": pista.light_id,
                "light_id_pista_d": pista.light_id_pista_d if pista.light_id_pista_d else "",
                "on_off": "",
                "off_valor" : pista.off_valor,
                "on_valor" : pista.on_valor,
                "on_premium_valor" : pista.on_premium_valor,
                "on_campeonato_valor" : pista.on_campeonato_valor,
                "nid": pista.nid,
                "activa": pista.activa 
            }
            pistas.append(pista_dict)







           
    else :    
        obtener_pistas_hytronik(uid, pid, pistas_hytronik)
        print ("pista Hytronik", pistas_hytronik)
        pistas_hytronik.sort(key=lambda p: p["name_light_ids"][0].lower() if p["name_light_ids"] else "")
        for pista in pistas_hytronik:

            print ("pista", pista["nid"] )
            pista_dict = {
                "pista_ht": pista["name_light_ids"][0],
                "tipo_iluminacion": _("Individual"),
                "light_id": pista["light_ids"],
                "pista_d": "",
                "light_id_pista_d": "",
                "on_off": "",
                "off_valor" : "10",
                "on_valor" : "55",
                "on_premium_valor" : "75",
                "on_campeonato_valor" : "95",
                "nid": pista["nid"],
                "activa": True
            }
            pistas.append(pista_dict)


    print(len(pistas), "pistas obtenidas")
    print("Pistas obtenidas:", pistas)
    
    return render_template(
        "courts_configuration.html",
        pid=pid,
        project_name=project_name,
        pistas=pistas,
        s_reservas=s_reservas,
        nid= pistas[0]["nid"],
        locale=get_locale() 
    )



@application.route('/cargar_configuracion_inicial_pistas', methods=['GET', 'POST'])

def cargar_configuracion_inicial_pistas():
    pid = session.get('pid')
    # Lógica para manejar el pid
    project_name = session.get('project_name')
    uid = session.get('uid')
    pistas_hytronik = []
    
    pistas = []
      
    obtener_pistas_hytronik(uid, pid, pistas_hytronik)
    print ("pista Hytronik", pistas_hytronik)
    pistas_hytronik.sort(key=lambda p: p["name_light_ids"][0].lower() if p["name_light_ids"] else "")
    project = Project.query.filter_by(pid=pid, uid=uid).first()
    if not project:
        return jsonify({'status': 'error', 'msg': f'No existe un proyecto con pid {pid}'}), 400

    #project_id = project.id  # Este es el id que LinkPistas espera como clave foránea
    for pista in pistas_hytronik:

        print ("pista", pista["nid"] )
        pista_dict = {
            "pista_ht": pista["name_light_ids"][0],           
            "light_id": pista["light_ids"],
            "pista_d": "",
            "light_id_pista_d": "",
            "on_off": "",
            "off_valor" : "10",
            "on_valor" : "55",
            "on_premium_valor" : "75",
            "on_campeonato_valor" : "95",
            "nid": pista["nid"],
            "activa": True
        }
        pistas.append(pista_dict)


    try:
        
        for p in pistas:
           
            nueva = LinkPistas(
                pid     = pid,
                pista_ht = p['pista_ht'],
                pista_d  = p.get('pista_d') or '',
                light_id = p['light_id'],
                light_id_pista_d = '',
                on_off = "0", 
                off_valor =p['off_valor'] or '',
                on_valor =p['on_valor'] or '',
                on_premium_valor =p['on_premium_valor'] or '',
                on_campeonato_valor =p['on_campeonato_valor'] or '',
                nid = p['nid'] ,
                activa = p['activa'],
            )
            db.session.add(nueva)

        db.session.commit()
       
    
    

    except Exception as e:
        db.session.rollback()
        print("❌ Error al salvar configuración de pistas:", str(e))
       
        return jsonify({'status': 'error', 'msg': str(e)}), 500




    print("Pistas recibidas:", pistas)
    return jsonify({
        'msg': f'Guardada la configuración de {len(pistas)} pistas para el Club {project_name}',
        'status': 'ok'
    }), 200


    










@application.route('/playtomic_configuration', methods=['GET', 'POST'])

def playtomic_configuration():
    pid = session.get('pid')
    # Lógica para manejar el pid
    project_name = session.get('project_name')
    s_reservas = request.args.get('s_reservas')
    uid = session.get('uid')
    pistas_bd=[]
    pistas = []

    print ("len pistas bd", len(pistas_bd))
    obtener_pistas_bd(pid, pistas_bd)
    if len (pistas_bd) != 0:
       
        for pista in pistas_bd:
            print ("pista", pista )
           
            if not pista.pista_d : 
                tipo_iluminacion = 1
                pista_d=""
            else :
                pista_d = pista.pista_d 
                tipo_iluminacion = 2

            pista_dict = {
                "id": pista.id,
                "pista_ht": pista.pista_ht,
                "pista_pt": pista.pista_pt,
                
            }
            pistas.append(pista_dict)
    
    
    return render_template(
        "playtomic_configuration.html",
        pid=pid,
        project_name=project_name,
        pistas=pistas,
        s_reservas=s_reservas,
        locale=get_locale() 
    )


@application.route('/matchpoint_configuration', methods=['GET', 'POST'])

def matchpoint_configuration():
    pid = session.get('pid')
    s_reservas = request.args.get('s_reservas')
    print ("s_reservas", s_reservas)
    # Lógica para manejar el pid
    project_name = session.get('project_name')
    uid = session.get('uid')
    pistas_bd=[]
    pistas = []
    obtener_pistas_bd(pid, pistas_bd)

    print ("len pistas matchpoint bd", len(pistas_bd))
    if len (pistas_bd) != 0:
       
        for pista in pistas_bd:
            print ("pista", pista )
           
            if not pista.pista_d : 
                tipo_iluminacion = 1
                pista_d=""
            else :
                pista_d = pista.pista_d 
                tipo_iluminacion = 2

            pista_dict = {
                "id": pista.id,
                "pista_ht": pista.pista_ht,
                "pista_mp": pista.pista_mp,
                "nombrepista_mp": pista.nombrepista_mp
                
            }
            pistas.append(pista_dict)
    
    
    return render_template(
        "matchpoint_configuration.html",
        pid=pid,
        project_name=project_name,
        pistas=pistas,
        s_reservas=s_reservas,
        locale=get_locale() 
    )


@application.route('/interrogar_playtomic', methods=['POST'])
def interrogar_playtomic():
    try:
        # 1. Obtener el valor enviado desde el JS
        data = request.get_json()
        pista = data.get('pista_pt')
        print ("PISTAPT", pista)

        if not pista:
            return jsonify({'error': 'Parámetro pista_pt no recibido'}), 400

        # 2. Llamar a tu función
        respuesta = estado_pista_playtomic(pista)
        print ("RESPUESTA", respuesta)
        
        try:
            parsed = json.loads(respuesta)
            if isinstance(parsed, dict) and "error" in parsed:
                return "sin_conexion"  # Error semántico desde la API
        except json.JSONDecodeError:
            pass  # No es JSON, podría ser 'true' o 'false'

        if respuesta.lower() == "true":
            estado = "reservada"
        elif respuesta.lower() == "false":
            estado= "no_reservada"
        else:
            estado= "sin_conexion"

        return jsonify({'estado': estado})

       
    except Exception as e:
        print("❌ Error en interrogar_playtomic:", str(e))
        return jsonify({'estado': 'sin_conexion'}), 500




@application.route('/interrogar_matchpoint', methods=['POST'])
def interrogar_matchpoint():
    try:
        # 1. Obtener el valor enviado desde el JS
        data = request.get_json()
        pista = data.get('pista_mp')
        print ("PISTAMP", pista)

        if not pista:
            return jsonify({'error': 'Parámetro pista_pt no recibido'}), 400

        # 2. Llamar a tu función
        status,respuesta = estado_pista_matchpoint(pista)
        print ("STATUS", status)
        print ("RESPUESTA", respuesta)
        estado = "sin_conexion"

        if status == 200:
            if isinstance(respuesta, bool):
                estado = "reservada" if respuesta else "no_reservada"
            else:
                # por si alguna vez viene como string
                estado = "reservada" if str(respuesta).strip().lower() == "true" else "no_reservada"
        else:
            estado= "sin_conexion"
        return jsonify({'estado': estado})
      
        

       
       
    except Exception as e:
        print("❌ Error en interrogar_matchpoint:", str(e))
        return jsonify({'estado': 'sin_conexion'}), 500
     



@application.route('/interrogar_hytronik', methods=['POST'])
def interrogar_hytronik():
    try:
        # 1. Obtener el valor enviado desde el JS
        data = request.get_json()
        pista = data.get('pista_ht')
        light_id = data.get('light_id')
        nid = data.get('nid')

       
        if not pista:
            return jsonify({'error': 'Parámetro pista_ht no recibido'}), 400

        # 2. Llamar a tu función
        status,respuesta,lightness = estado_pista_hytronik(UID_HYTRONIK,nid,light_id)
       
        
        if isinstance(respuesta, dict):
            # Caso 1: ya es un dict tipo {"code":0,"msg":"SUCCESS",...}
            msg = respuesta.get("msg", "No encontrado")

        elif isinstance(respuesta, str):
            # Caso 2: puede ser JSON o solo un texto plano
            try:
                parsed = json.loads(respuesta)  # intenta parsear como JSON
                if isinstance(parsed, dict):
                    msg = parsed.get("msg", "No encontrado")
                    respuesta = parsed  # por si luego quieres usarla como dict
                else:
                    # El JSON no era un dict (raro, pero posible)
                    msg = "No encontrado"
            except ValueError:
                # No es JSON, será algo como "SUCCESS" o "ERROR"
                msg = respuesta  # usamos la cadena tal cual

        else:
            # Cualquier otro tipo (None, int, etc.)
            msg = "No encontrado"

        # --- Lógica de estado en base a status + msg ---

        if status == 200 and msg == "SUCCESS":
            estado = "Conectada"
        else:
            estado = "Sin_conexión"

        return jsonify({
            'estado': estado,
            'lightness': lightness
        })
      
        

       
       
    except Exception as e:
        print("❌ Error en interrogar_hytronik:", str(e))
        return jsonify({'estado': 'sin_conexion'}), 500
     






@application.route('/salvar_configuracion_playtomic', methods=['GET', 'POST'])

def salvar_configuracion_playtomic():
    pid = session.get('pid')
    # Lógica para manejar el pid
    project_name = session.get('project_name')
    uid = session.get('uid')
    payload = request.get_json()
    pistas  = payload.get('pistas', [])
       
    try:
        for p in pistas:

            pista_id = p.get('pista_id')
            
            pista = db.session.get(LinkPistas, pista_id)


            print ("PISTA_ID", pista_id)

            if not pista:
                continue  # O lanza error si debería existir sí o sí

           
            pista.pista_pt = p.get('pista_pt')
           
        Project.query.filter_by(pid=pid).update({'s_reservas': 'playtomic'})
        db.session.commit()

        print("Configuración de pistas Playtomic guardada correctamente.")
        return jsonify({'status': 'ok', 'msg': 'Configuración Pistas Playtomic guardadas correctamente'})

    except Exception as e:
        db.session.rollback()
        return jsonify({'status': 'error', 'msg': str(e)}), 500




    print("Pistas recibidas:", pistas)
    return jsonify({
        'msg': f'Guardada la configuración de {len(pistas)} pistas para el Club {project_name}',
        'status': 'ok'
    }), 200
    

@application.route('/salvar_configuracion_matchpoint', methods=['GET', 'POST'])

def salvar_configuracion_matchpoint():
    pid = session.get('pid')
    # Lógica para manejar el pid
    project_name = session.get('project_name')
    uid = session.get('uid')
    payload = request.get_json()
    pistas  = payload.get('pistas', [])
       
    try:
        for p in pistas:

            pista_id = p.get('pista_id')
            
            pista = db.session.get(LinkPistas, pista_id)


            print ("PISTA_ID", pista_id)
            print ("PISTA_MP", p.get('pista_mp'))
            print ("NOMBRE_PISTA_MP", p.get('nombrepista_mp'))

            if not pista:
                continue  # O lanza error si debería existir sí o sí

           
            pista.pista_mp = p.get('pista_mp')
            pista.nombrepista_mp = p.get('nombrepista_mp')
           
        Project.query.filter_by(pid=pid).update({'s_reservas': 'matchpoint'})
        db.session.commit()

        print("Configuración de pistas MatchPoint guardada correctamente.")
        return jsonify({'status': 'ok', 'msg': 'Configuración Pistas MatchPoint guardadas correctamente'})

    except Exception as e:
        db.session.rollback()
        return jsonify({'status': 'error', 'msg': str(e)}), 500




    print("Pistas recibidas:", pistas)
    return jsonify({
        'msg': f'Guardada la configuración de {len(pistas)} pistas para el Club {project_name}',
        'status': 'ok'
    }), 200
    




@application.route('/salvar_configuracion_pistas', methods=['GET', 'POST'])

def salvar_configuracion_pistas():
    pid = session.get('pid')
    # Lógica para manejar el pid
    project_name = session.get('project_name')
    uid = session.get('uid')
    payload = request.get_json()
    pistas  = payload.get('pistas', [])
    project = Project.query.filter_by(pid=pid, uid=uid).first()
    if not project:
        return jsonify({'status': 'error', 'msg': f'No existe un proyecto con pid {pid}'}), 400

    #project_id = project.id  # Este es el id que LinkPistas espera como clave foránea
    project_id = pid
    try:
        # 1. Borrar todas las pistas anteriores de ese pid
        LinkPistas.query.filter_by(pid=project_id).delete()

       
        
        # 2. Insertar nuevas pistas
        for p in pistas:
           
            nueva = LinkPistas(
                pid     = project_id,
                pista_ht = p['PistaHT'],
                pista_d  = p.get('PistaC') or '',
                light_id = p['light_id'],
                light_id_pista_d = p['light_id_pista_d'] or '',
                on_off = "0", 
                off_valor =p['off_valor'] or '',
                on_valor =p['on_valor'] or '',
                on_premium_valor =p['on_premium_valor'] or '',
                on_campeonato_valor =p['on_campeonato_valor'] or '',
                nid = p['nid'] ,
                activa = p['activa'],
            )
            db.session.add(nueva)

        db.session.commit()
       
    
    

    except Exception as e:
        db.session.rollback()
        print("❌ Error al salvar configuración de pistas:", str(e))
       
        return jsonify({'status': 'error', 'msg': str(e)}), 500




    print("Pistas recibidas:", pistas)
    return jsonify({
        'msg': f'Guardada la configuración de {len(pistas)} pistas para el Club {project_name}',
        'status': 'ok'
    }), 200





@application.route('/delete_configuracion_actual', methods=['DELETE'])
def delete_configuracion_actual():
    
    pid = session.get('pid')
    uid = session.get('uid')
    project = Project.query.filter_by(pid=pid, uid=uid).first()
    if not project:
        return jsonify({'status': 'error', 'msg': f'No existe un proyecto con pid {pid}'}), 400

    project_id = project.id  # Este es el id que LinkPistas espera como clave foránea
    pistas_hytronik = []
    pistas = []
   
    pistas = [] 
    try:
        LinkPistas.query.filter_by(pid=project_id).delete()
        Project.query.filter_by(pid=pid).update({'s_reservas': ''})
        db.session.commit()
        obtener_pistas_hytronik(uid, pid, pistas_hytronik)
        print ("pista Hytronik", pistas_hytronik)
       
        pistas_hytronik.sort(key=lambda p: p["name_light_ids"][0].lower() if p["name_light_ids"] else "")
        for pista in pistas_hytronik:
            print ("pista", pista )
            pista_dict = {
                "pista_ht": pista["name_light_ids"][0],
                "tipo_iluminacion": "Individual",
                "light_id": pista["light_ids"],
                "pista_d": "",
                "light_id_pista_d": ""
            }
            pistas.append(pista_dict)


      
        print("Pistas obtenida depues del borrado:", pistas)
           
        return jsonify({
            'msg': 'Configuración eliminada con éxito',
            #'html': html_actualizado
        }),200
        
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'msg': f'Error al eliminar configuración: {str(e)}'}), 500



      
@application.route('/delete_pistas_pt', methods=['DELETE'])
def delete_pistas_pt():
    
    pid = session.get('pid')
    uid = session.get('uid')
    project = Project.query.filter_by(pid=pid, uid=uid).first()
    if not project:
        return jsonify({'status': 'error', 'msg': f'No existe un proyecto con pid {pid}'}), 400

    
    pistas_bd = []
    pistas = [] 

   
    try:
        
        LinkPistas.query.filter_by(pid=project.id).update({'pista_pt': None})
        db.session.commit()
        obtener_pistas_bd(pid, pistas_bd)
        if pistas_bd:
        
            for pista in pistas_bd:
               

                pista_dict = {
                    "id": pista.id,
                    "pista_ht": pista.pista_ht,
                    "pista_pt": pista.pista_pt,
                    
                }
                pistas.append(pista_dict)
   
       
        return jsonify({
            'status': 'ok',
           
        })
       
        
        
    except Exception as e:
        db.session.rollback()
        print(traceback.format_exc())  # <--- imprime el error completo
        app.logger.error(f"Error al eliminar configuración: {e}")
        return jsonify({'msg': f'Error al eliminar configuración: {str(e)}'}), 500



    
    
    



     
@application.route('/delete_pistas_mp', methods=['DELETE'])
def delete_pistas_mp():
    
    pid = session.get('pid')
    uid = session.get('uid')
    project = Project.query.filter_by(pid=pid, uid=uid).first()
    if not project:
        return jsonify({'status': 'error', 'msg': f'No existe un proyecto con pid {pid}'}), 400

    
    pistas_bd = []
    pistas = [] 

   
    try:
        
        LinkPistas.query.filter_by(pid=project.id).update(
            {'pista_mp': None, 'nombrepista_mp': None},
            synchronize_session=False
)
        db.session.commit()
        obtener_pistas_bd(pid, pistas_bd)
        if pistas_bd:
        
            for pista in pistas_bd:
               

                pista_dict = {
                    "id": pista.id,
                    "pista_ht": pista.pista_ht,
                    "pista_mp": pista.pista_mp,
                    "nombrepista_mp": pista.nombrepista_mp,
                    
                }
                pistas.append(pista_dict)
   
       
        return jsonify({
            'status': 'ok',
           
        })
       
        
        
    except Exception as e:
        db.session.rollback()

        print("❌ Error al eliminar configuración de pistas MatchPoint:", str(e))
        
        return jsonify({'msg': f'Error al eliminar configuración: {str(e)}'}), 500



    
    
    




@application.route('/horarios_mes')
def horarios_mes():
    pid = session.get('pid')

    try:
        mes = int(request.args.get('mes'))
        anio = int(request.args.get('anio'))
    except (TypeError, ValueError):
        return jsonify({'error': 'Parámetros inválidos'}), 400

    resumen = obtener_resumen_horarios_mes(pid, anio, mes)
    print("anual", anio, "mes", mes)

    print("Resumen de horarios del mes:", resumen)
    return jsonify(resumen)




@application.route('/logout', methods=['GET', 'POST'])
def logout():
    session.clear()  # Elimina todos los datos de sesión
    return redirect(url_for('login'))  # Cambiá 'login' por tu vista de inicio o login

    


# Función para crear la base de datos si no existe
#def crear_base_si_no_existe():
#    with application.app_context():
#        db.create_all()

# Crear la base de datos y las tablas
crear_base_si_no_existe()


if  __name__ == "__main__":     application.run(host='0.0.0.0', port=8000, debug=False, use_reloader=False)




