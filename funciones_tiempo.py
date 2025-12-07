
from datetime import datetime,timedelta,timezone,date
from models import Horario, AsignacionDiaria,AsignacionMensual,AsignacionSemanal, FranjaLuzServicio
from calendar import monthrange




HORA_CAMBIO_CICLO = "04:00:00"

hora_cambio_ciclo = datetime.strptime(HORA_CAMBIO_CICLO, '%H:%M:%S').time()


def normalizar_hora_hhmm(hora_str):
    try:
        hora_obj = datetime.strptime(hora_str, "%H:%M:%S").time()
    except ValueError:
        hora_obj = datetime.strptime(hora_str, "%H:%M").time()
    return hora_obj.strftime("%H:%M")



def convertir_a_segundos(hora_str):
    h, m, s = map(int, hora_str.split(":"))
    hc,mc,sc = map(int, HORA_CAMBIO_CICLO.split(":"))
    segundos = h * 60 *60 + m*60 +s
    if (h < hc) :  # Consideramos que las horas menores a CAMBIO DE CICLO pertenecen al día anterior
        segundos += 24 * 60 * 60
    return segundos


# Comparación de horas
def comparar_horas(hora1, hora2):
    return convertir_a_segundos(hora1.strftime("%H:%M:%S")) > convertir_a_segundos(hora2.strftime("%H:%M:%S")) 

   
hora_actual_dt = datetime.now(timezone.utc) + timedelta(hours=2)

hora_actual=hora_actual_dt.time()



fecha_base = datetime.today().date()  # Usamos la fecha de hoy



hora_cambio_ciclo = datetime.strptime(HORA_CAMBIO_CICLO,"%H:%M:%S").time()

def hora_referencia(hora, base):
    delta = (datetime.combine(datetime.today(), hora) -
             datetime.combine(datetime.today(), base))
    if delta.total_seconds() < 0:
        delta += timedelta(days=1)
    return delta



def obtener_horario_para_fecha(pid, fecha):

    """
        Devuelve el horario y sus franjas asociados a una asignación diaria específica.

        Args:
            pid (int): ID del club.
            fecha (date): Fecha de la asignación.

        Returns:
            tuple: (Horario, list[FranjaLuzServicio]) si existe asignación, de lo contrario (None, None)
    """
    franjas = None
    
    # 1. Asignación diaria
    asignacion_diaria = AsignacionDiaria.query.filter_by(pid=pid, fecha=fecha).first()


    if asignacion_diaria:
        
        horario = Horario.query.get(asignacion_diaria.id_horario)
        if horario :
            franjas = FranjaLuzServicio.query.filter_by(id_horario=asignacion_diaria.id_horario).all()
        return horario, franjas
 



    # 2. Asignación semanal
    dia_semana = fecha.isoweekday()  # 0=lunes, 6=domingo
    asignacion_semanal = AsignacionSemanal.query.filter_by(pid=pid, dia_semana=dia_semana).first()
    
    if asignacion_semanal:
        horario= Horario.query.get(asignacion_semanal.id_horario)
        if horario :
            franjas = FranjaLuzServicio.query.filter_by(id_horario=horario.id_horario).all()
        return horario, franjas
 

    # 3. Asignación mensual
    asignacion_mensual = AsignacionMensual.query.filter_by(
        pid=pid,
        mes=fecha.month,
        anio=fecha.year
    ).first()
    if asignacion_mensual:
        horario = Horario.query.get(asignacion_mensual.id_horario)
        if horario :
            franjas = FranjaLuzServicio.query.filter_by(id_horario=horario.id_horario).all()
        return horario, franjas
 
   

    # 4. Horario básico por defecto
    horario = Horario.query.filter_by(pid=pid, nombre='default').first()

   

    if horario :
            franjas = FranjaLuzServicio.query.filter_by(id_horario=horario.id_horario).all()
    return horario, franjas
 

def obtener_resumen_horarios_mes(pid: int, anio: int, mes: int):
    """
    Devuelve un diccionario con los horarios (id y nombre) para todos los días restantes del mes,
    con las fechas en formato 'YYYY-MM-DD' (string).

    Args:
        pid (int): ID del club.
        anio (int): Año deseado.
        mes (int): Mes deseado (1-12).

    Returns:
        dict[str] = {'id_horario': int, 'nombre': str} o None si no hay horario.
    """
    hoy = date.today()
    resultado = {}

    # Obtener el número total de días del mes
    _, dias_en_mes = monthrange(anio, mes)

    # Determinar el día de inicio (hoy si es el mes actual)
    dia_inicio = hoy.day if hoy.year == anio and hoy.month == mes else 1

    for dia in range(dia_inicio, dias_en_mes + 1):
        fecha_actual = date(anio, mes, dia)
        fecha_str = fecha_actual.isoformat()

        horario, _ = obtener_horario_para_fecha(pid, fecha_actual)

        if horario:
            resultado[fecha_str] = {
                'id_horario': horario.id_horario,
                'nombre': horario.nombre
            }
        else:
            resultado[fecha_str] = None

    return resultado