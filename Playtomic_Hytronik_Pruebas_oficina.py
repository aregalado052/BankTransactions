import json
import random
import sys
from models import Horario

from app_init import create_app
from funciones_tiempo import obtener_horario_para_fecha
import random

import pycurl
from io import BytesIO
from app_init import db

from zoneinfo import ZoneInfo

from datetime import datetime, time, timedelta,timezone
import time as tm
from models import LinkPistas, Project
from sqlalchemy.exc import OperationalError

from Funciones_Hytronik import apagar_pista,regular_pista,obtener_datos_appi_hytronik
from funciones import estado_reserva_pista
from config import LAMBDA

if LAMBDA : application = create_app()
else : 
    from app_init import application

from funciones_tiempo import obtener_horario_para_fecha
    


#NID_OFICINA = "18683"
#NID_M4= "16606" 
#UID = "766"
#PID=3461
UMBRAL_ON = 28
#MIN="5"
#MAX ="55"
HORA_INICIO = "07:50:00"
HORA_FIN = "23:59:59"
#CLUB = "OFICINA" # M4, OFICINA
#ENTORNO = "PRUEBAS" #PRUEBAS, REAL
#PLAYTOMIC= "OFF" # ON,OFF
ONOFF_PISTAS = "false" # true, false
#TIEMPO_EXTRA_INCIO = 10
#TIEMPO_EXTRA_FIN = 30
#HORARIO_BD = "ON" # ON/OFF indica que el horario se consigue de la Base de Datos

HORA_CAMBIO_CICLO = "04:00:00"

#HORA_INICIO_APAGAR_LUZ_SERVICIO ="09:00:00"
#HORA_FIN_APAGAR_LUZ_SERVICIO ="22:00:00"


token=""

#application = create_app()
#uid =  p1.get("uid")
#pid = p1.get("pid")

#UID = str(uid)
#print ("UID: " + UID)
#PID = int(pid)
#print ("PID: " + str(PID))

def lambda_handler (PID, UID) :

    if PID==14038 :
       
        ONOFF_PISTAS = "false" # true, false
    else :
        
        ONOFF_PISTAS = "true" # true, false

    # Convierte a segundos teniendo en cuenta el cambio de Ciclo



    hora_inicio = datetime.strptime(HORA_INICIO, "%H:%M:%S").time()

    hora_fin = datetime.strptime(HORA_FIN, "%H:%M:%S").time()

    #hora_actual_dt = datetime.utcnow() + timedelta(hours=1)

    TZ = ZoneInfo("Europe/Madrid")

    hora_actual_dt = datetime.now(TZ)



   

    hora_actual=hora_actual_dt.time()

    hora_cambio_ciclo = datetime.strptime(HORA_CAMBIO_CICLO,"%H:%M:%S").time()



    fecha_base = datetime.today().date()  # Usamos la fecha de hoy

    with application.app_context():
        horario, franjas = obtener_horario_para_fecha(PID, fecha_base)

  

    if horario:
        hora_inicio = horario.hora_inicio
        hora_fin = horario.hora_fin
        print(f"Horario de Reservas: {fecha_base} - {horario.hora_inicio} a {horario.hora_fin}")
        print("Franjas Iluminación de Servicio asignadas:", franjas)
        if (franjas):
           
            for franja in franjas:
                print(f" → {franja.hora_inicio} - {franja.hora_fin}")
       
    else:
        print("No se encontró asignación diaria para ese PID y fecha.")
        

    if es_horario_apagado_total(hora_actual, hora_inicio, hora_fin, franjas) :  
        print("Horario Fuera de Servicio. Pistas en OFF :", hora_actual)
        return {
        "statusCode": 200
        }  

    else :

        try:
            project = Project.query.filter_by(pid=PID, uid=UID).first()
            
        except OperationalError:
            db.session.rollback()
            #return {
            #   "statusCode": 500
            #   }  
            return         
        
        

        

        

        link_pistas = obtener_link_pistas_activas(PID)

        print("Link Pistas desde BD:", link_pistas)

            
            #link_pistas = [
                
            #    {"PistaPT": "0001477", "PistaHT": "luminaria negra izquierda ","On/Off":"0","Off":MIN,"On":MAX,"lightID":"000000", "Pista D":"", "lightID_Pista D":"000000", "lightness":"0"},
            #    {"PistaPT": "0001478", "PistaHT": "luminaria azul derecha ","On/Off":"0","Off":"0","On":MAX,"lightID":"000000", "Pista D":"", "lightID_Pista D":"000000", "lightness":"0"},
            #
                
            #]

            #NID= NID_OFICINA

                





        

        

        

        if isinstance(link_pistas, dict):
            link_pistas = [link_pistas]  # Convertir a lista si es un solo diccionario

        if(link_pistas) : codigo, mensaje, link_pistas = respuesta= obtener_datos_appi_hytronik (UID,link_pistas=link_pistas)



        if es_horario_reservas (hora_actual, hora_inicio, hora_fin,hora_cambio_ciclo):

            print("Horario de Reservas :", hora_actual)
          
           
            i=0
            for pistas in link_pistas:



                respuesta = estado_reserva_pista(pistas,project) 

              
                print ("Pista lightness", pistas["lightness"], " : ", UMBRAL_ON)
                if bool(respuesta) and int(pistas["lightness"]) < int(UMBRAL_ON) :   
                   
                    print ("Enciendo Pista ", pistas["PistaHT"], "Ajustando la regulación ", pistas["On"])

                    if (pistas["Pista D"]) != "" :
                        print ("Enciendo Pista ", pistas["Pista D"], "Ajustando la regulación ", pistas["On"])

                    if(ONOFF_PISTAS == "true"):
                        response_body= regular_pista (UID,pistas["NID"],pistas["lightID"],pistas ["On"])
                        print("Respuesta: ", response_body)

                        if (pistas["Pista D"]) != "" :
                            response_body= regular_pista (UID,pistas["NID"],pistas["lightID_Pista D"],pistas ["On"])
                            print("Respuesta: ", response_body)
                else :
                    if not bool(respuesta) :

                        if(int(pistas["lightness"])> int(UMBRAL_ON)):
                            if (pistas["Off"]=="0"):
                                print ("Apago Pista ", pistas["PistaHT"], "Poniendola en OFF")
                                if (pistas["Pista D"]) != "" :
                                        print ("Apago Pista ", pistas["Pista D"], "Poniendola en OFF")
                            

                                if(ONOFF_PISTAS == "true"): 

                                    response_body=apagar_pista(UID,pistas["NID"],pistas["lightID"])
                                    print("Respuesta: ", response_body)

                                    if (pistas["Pista D"]) != "" :

                                        response_body=apagar_pista(UID,pistas["NID"],pistas["lightID_Pista D"])
                                        print("Respuesta: ", response_body)

                            else: 
                                print ("hora actual", hora_actual)
                                print("franjas", franjas)

                                if es_horario_iluminacion_servicio_activa(hora_actual, franjas) :
                                    print("Apago Pista ",pistas["PistaHT"], "Regulando la pista a ", pistas["Off" ])

                                    if (pistas["Pista D"]) != "" :
                                            print ("Apago Pista ", pistas["Pista D"], "Regulando la pista a ", pistas["Off" ])

                                    if(ONOFF_PISTAS == "true"): 

                                        response_body= regular_pista (UID,pistas["NID"],pistas["lightID"],pistas ["Off"])
                                        print("Respuesta: ", response_body)
                                    
                                        if (pistas["Pista D"]) != "" :

                                            response_body= regular_pista (UID,pistas["NID"],pistas["lightID_Pista D"],pistas ["Off"])
                                            print("Respuesta: ", response_body)
                                else :
                                    # Si la pista esta regulada al mínimo y deberia estar apagada la apago OFF
                                    print ("Apago Pista ", pistas["PistaHT"], "Poniendola en OFF")
                                    if (pistas["Pista D"]) != "" :
                                            print ("Apago Pista ", pistas["Pista D"], "Poniendola en OFF")
                                    if(ONOFF_PISTAS == "true"): 

                                        response_body=apagar_pista(UID,pistas["NID"],pistas["lightID"])
                                        print("Respuesta: ", response_body)

                                        if (pistas["Pista D"]) != "" :

                                            response_body=apagar_pista(UID,pistas["NID"],pistas["lightID_Pista D"])
                                            print("Respuesta: ", response_body)
                                    



                        else :
                        #  # Si no tengo reserva y la pista esta encendida por debajo del UMBRAL_ON o apagada

                            if ((pistas["Off"]!="0") and (str(pistas["lightness"]) == "0")) : 
                                # Si la pista esta apagada OFF y debería estar regulada al mínimo la regulo
                                if es_horario_iluminacion_servicio_activa(hora_actual, franjas) :
                                    print("Apago Pista ",pistas["PistaHT"], "Regulando la pista a ", pistas["Off" ])
                                    
                                    if (pistas["Pista D"]) != "" :
                                            print ("Apago Pista ", pistas["Pista D"], "Regulando la pista a ", pistas["Off" ])
                                    
                                    if(ONOFF_PISTAS == "true"): 

                                        response_body= regular_pista (UID,pistas["NID"],pistas["lightID"],pistas ["Off"])
                                        print("Respuesta: ", response_body)
                                    
                                        if (pistas["Pista D"]) != "" :

                                            response_body= regular_pista (UID,pistas["NID"],pistas["lightID_Pista D"],pistas ["Off"])
                                            print("Respuesta: ", response_body)
                                else: 
                                
                                    # Si la pista esta regulada al mínimo y deberia estar apagada la apago OFF
                                    print ("Apago Pista ", pistas["PistaHT"], "Poniendola en OFF")
                                    if (pistas["Pista D"]) != "" :
                                            print ("Apago Pista ", pistas["Pista D"], "Poniendola en OFF")
                                    if(ONOFF_PISTAS == "true"): 

                                        response_body=apagar_pista(UID,pistas["NID"],pistas["lightID"])
                                        print("Respuesta: ", response_body)

                                        if (pistas["Pista D"]) != "" :

                                            response_body=apagar_pista(UID,pistas["NID"],pistas["lightID_Pista D"])
                                            print("Respuesta: ", response_body)



                            else :
                                if ((pistas["Off"]=="0") and (str(pistas["lightness"]) != "0")) :

                                    # Si la pista esta regulada al mínimo y deberia estar apagada la apago OFF
                                    print ("Apago Pista ", pistas["PistaHT"], "Poniendola en OFF")
                                    if (pistas["Pista D"]) != "" :
                                            print ("Apago Pista ", pistas["Pista D"], "Poniendola en OFF")
                                

                                    if(ONOFF_PISTAS == "true"): 

                                        response_body=apagar_pista(UID,pistas["NID"],pistas["lightID"])
                                        print("Respuesta: ", response_body)

                                        if (pistas["Pista D"]) != "" :

                                            response_body=apagar_pista(UID,pistas["NID"],pistas["lightID_Pista D"])
                                            print("Respuesta: ", response_body)




                i+=1

            #return {
            #   "statusCode": 200
            #   }  
            
            

        else : 

            if es_horario_iluminacion_servicio_activa(hora_actual, franjas) :
            

            # Apago todas las pistas menos las de servicio que las dejo reguladas al mínimo

                print("Horario de iluminación de cortesía. Pistas de servicio reguladas al mínimo :", hora_actual)

                for pistas in link_pistas:
                    if(int(pistas["lightness"])> UMBRAL_ON):
                        if (pistas["Off"]=="0"):
                            print ("Apago Pista ", pistas["PistaHT"], "Poniendola en OFF")
                            if (pistas["Pista D"]) != "" :
                                    print ("Apago Pista ", pistas["Pista D"], "Poniendola en OFF")

                            

                            if(ONOFF_PISTAS == "true"): 

                                response_body=apagar_pista(UID,pistas["NID"],pistas["lightID"])
                            
                                print("Respuesta: ", response_body)

                                if (pistas["Pista D"]) != "" :

                                    response_body=apagar_pista(UID,pistas["NID"],pistas["lightID_Pista D"])
                                    print("Respuesta: ", response_body)
                                    
                        else: 
                            print("Regulamos Pista ",pistas["PistaHT"], "Regulando la pista a ", pistas["Off" ])

                            if (pistas["Pista D"]) != "" :
                                    print ("Regulamos Pista ", pistas["Pista D"], "Regulando la pista a ", pistas["Off" ])

                            if(ONOFF_PISTAS == "true"): 

                                response_body= regular_pista (UID,pistas["NID"],pistas["lightID"],pistas ["Off"])
                                print("Respuesta: ", response_body)

                                if (pistas["Pista D"]) != "" :

                                    response_body= regular_pista (UID,pistas["NID"],pistas["lightID_Pista D"],pistas ["Off"])
                                    print("Respuesta: ", response_body)

            # return {
                #    "statusCode": 200
                #   }  

            
            
            
    if es_horario_apagar_pistas (fecha_base, hora_actual, hora_inicio, hora_fin, franjas) :                       

        print("Horario de apagar pistas total. Pistas en OFF :", hora_actual)

        for pistas in link_pistas:
            
            print ("Apago Pista ", pistas["PistaHT"], "Poniendola en OFF")
            if (pistas["Pista D"]) != "" :
                    print ("Apago Pista ", pistas["Pista D"], "Poniendola en OFF")
            

            if(ONOFF_PISTAS == "true"): 

                response_body=apagar_pista(UID,pistas["NID"],pistas["lightID"])
                print("Respuesta: ", response_body)

                if (pistas["Pista D"]) != "" :
                    response_body=apagar_pista(UID,pistas["NID"],pistas["lightID_Pista D"])
                    print("Respuesta: ", response_body)
    return {
        "statusCode": 200
        }                   



# helpers.py (o donde prefieras)

def link_pista_to_dict(row):
    """
    Convierte un objeto LinkPistas en el dict requerido por tu payload.
    - use_minmax_literals=True -> usa "MIN"/"MAX" literalmente para Off/On
      (como en tu ejemplo)
    - use_minmax_literals=False -> usa los valores numéricos de la tabla
      (row.off_valor / row.on_valor)
    """
    
    return {
        "PistaPT": row.pista_pt or "",
        "PistaHT": row.pista_ht or "",
        "On/Off":  row.on_off  or "0",
        "Off":     row.off_valor,
        "On":      row.on_valor,
        "NID":     row.nid or "000000"  ,
        "lightID": row.light_id or "000000",
        "Pista D": row.pista_d or "",
        "lightID_Pista D": row.light_id_pista_d or "000000",
        "lightness": "0",  # si luego quieres que salga de DB, cámbialo aquí
    }


def obtener_link_pistas_activas(pid: int):
    # si solo quieres activas, deja el filtro activa=True
    filas = (
        db.session.query(LinkPistas)
        .filter_by(pid=pid, activa=True)
        .order_by(LinkPistas.id.asc())
        .all()
    )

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


def convertir_a_segundos(hora_str):
    h, m, s = map(int, hora_str.split(":"))
    hc,mc,sc = map(int, HORA_CAMBIO_CICLO.split(":"))    
    segundos = h * 60 *60 + m*60 +s
    if h < hc :  # Consideramos que las horas menores a CAMBIO DE CICLO pertenecen al día anterior
        segundos += 24 * 60 * 60
    return segundos

# Comparación de horas
def comparar_horas(hora1, hora2):

    """
    Compara horas .

    Args:
        hora1 (time)
        hora2 (time)
    Returns:
        True o False  .
    """
    return convertir_a_segundos(hora1.strftime("%H:%M:%S")) > convertir_a_segundos(hora2.strftime("%H:%M:%S"))     


def es_horario_apagar_pistas (fecha_base, hora_actual, hora_inicio, hora_fin, franjas) :
    """
    Retorna True si hora_actual está entre la hora fin
    o si está dentro de alguna franja en la lista y hora_fin extra de 3 minutos,
    """
    # Verificar si está en el horario principal
    hora_fin_dt = datetime.combine(fecha_base, hora_fin)
    hora_apagado_total_dt= hora_fin_dt + timedelta(minutes= 5)
    hora_apagado_total= hora_apagado_total_dt.time()

    



    if comparar_horas(hora_actual, hora_inicio) and comparar_horas(hora_apagado_total, hora_actual):
        return False

    # Verificar si pertenece a alguna franja
    for franja_item in franjas:
        inicio = franja_item.hora_inicio
        fin= franja_item.hora_fin
        fin_dt = datetime.combine(fecha_base, fin)
        hora_apagado_total_dt= fin_dt + timedelta(minutes= 5)
        hora_apagado_total= hora_apagado_total_dt.time()


    
            # Franja normal
        if comparar_horas( hora_actual,inicio) and comparar_horas(hora_apagado_total, hora_actual):
                return False

    return(True)

def es_horario_apagado_total(hora_actual, hora_inicio, hora_fin, franjas):
        """
        Retorna False si hora_actual está entre hora_inicio y hora_fin,
        o si está dentro de alguna franja en la lista.
        """
        # Verificar si está en el horario principal
        if comparar_horas(hora_actual, hora_inicio) and comparar_horas(hora_fin, hora_actual):
            return False

        # Verificar si pertenece a alguna franja
        for franja_item in franjas:
            inicio = franja_item.hora_inicio
            fin= franja_item.hora_fin

        
                # Franja normal
            if comparar_horas( hora_actual,inicio) and comparar_horas(fin, hora_actual):
                    return False
            
        return True

def es_horario_reservas (hora_actual, hora_inicio, hora_fin,hora_cambio_ciclo) :
        if (hora_fin > hora_cambio_ciclo):
            if (hora_actual< hora_fin ) and (hora_actual > hora_inicio ) : 
                return True
            else :  
                return False
                        
        else :
            if(hora_actual> hora_inicio ):
                    return True
            else :
                if(hora_actual< hora_cambio_ciclo) :
                    if (hora_actual> hora_fin ):
                        return False
                    else :
                        return True


def es_horario_iluminacion_servicio_activa(hora_actual, franjas) :
    """
    Usa la función comparar_horas para verificar si hora_actual cae en alguna franja.
    """
  
    
    if franjas:
        for franja_item in franjas:
            inicio = franja_item.hora_inicio
            fin = franja_item.hora_fin
        if comparar_horas(hora_actual, inicio) and comparar_horas(fin, hora_actual):
            return True
    return False