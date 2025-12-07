
from sqlalchemy import Column, Integer, ForeignKey, SmallInteger, Date
from datetime import datetime

from app_init import db





# Tabla intermedia para relación muchos-a-muchos entre User y Project
user_project = db.Table('user_project',
    db.Column('uid', db.Integer, db.ForeignKey('user.id'), primary_key=True),
    db.Column('pid', db.Integer, db.ForeignKey('project.id'), primary_key=True)
)


# Modelo Account
class Account(db.Model):
    __tablename__ = 'account'

    uid = db.Column(db.Integer, primary_key=True, autoincrement=True)
    name = db.Column(db.String(100), nullable=False)

    users = db.relationship('User', backref='account', cascade='all, delete')
    projects = db.relationship('Project', backref='account', cascade='all, delete')






# Definir el modelo de usuario


class User(db.Model):
    __tablename__ = 'user'

    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(150), nullable=False)
    email = db.Column(db.String(150), unique=True, nullable=True)
    password = db.Column(db.String(150), nullable=True)
    uid = db.Column(db.Integer, db.ForeignKey('account.uid'), nullable=True)
    uid_hytronik = db.Column(db.Integer, nullable=False)

    projects = db.relationship(
        'Project',
        secondary='user_project',
        back_populates='users'
    )




# Modelo ResetToken
class ResetToken(db.Model):
    __tablename__ = 'reset_token'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    token = db.Column(db.String(255), unique=True, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.now, nullable=False)
    expires_at = db.Column(db.DateTime, nullable=False)

    user = db.relationship('User', backref='reset_tokens')

    
class Project(db.Model):
    __tablename__ = 'project'

    id = db.Column(db.Integer, primary_key=True)
    pid = db.Column(db.Integer, nullable=False)
    name = db.Column(db.String(255), nullable=False)
    uid = db.Column(db.Integer, db.ForeignKey('account.uid'), nullable=False)
    scheduler_name = db.Column(db.String(255), nullable=True)
    scheduler_arn = db.Column(db.String(512), nullable=True)
    ruta_login = db.Column(db.String(512), nullable=True)
    s_reservas = db.Column(db.String(60),nullable=True)


    users = db.relationship(
        'User',
        secondary='user_project',
        back_populates='projects'
    )

    horarios = db.relationship(
        'Horario',
        primaryjoin='Project.pid==foreign(Horario.pid)',
        backref='project'
    )


class LinkPistas(db.Model):
    __tablename__ = 'link_pistas'
    __table_args__ = (
        db.UniqueConstraint('pid', 'pista_ht', name='uq_pid_pistaht'),
        db.UniqueConstraint('light_id', name='uq_link_pistas_light_id'),
    )

    id = db.Column(db.Integer, primary_key=True)
    #pid = db.Column(db.Integer, db.ForeignKey('project.id'), nullable=False)
    
    pid = db.Column(db.Integer, db.ForeignKey('project.pid', ondelete='CASCADE'), nullable=False)
    pista_pt = db.Column(db.String(50))
    pista_ht = db.Column(db.String(100))
    pista_mp = db.Column(db.String(10))
    nombrepista_mp = db.Column(db.String(100))
    on_off = db.Column(db.String(10))
    off_valor = db.Column(db.String(50))
    on_valor = db.Column(db.String(50))
    on_premium_valor = db.Column(db.String(50))         
    on_campeonato_valor = db.Column(db.String(50))      
    light_id = db.Column(db.String(50))
    pista_d = db.Column(db.String(100))
    light_id_pista_d = db.Column(db.String(50))
    nid = db.Column( db.Integer, nullable=False)
    activa = db.Column(db.Boolean, nullable=False, default=True)
       
    # Relación explícita con Project.pid (NO con Project.id)
    project = db.relationship(
        'Project',      
        backref='link_pistas'
    )



# Modelo Network
class Network(db.Model):
    __tablename__ = 'network'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    nid = db.Column(db.Integer, nullable=True)
    name = db.Column(db.String(255), nullable=False)
    pid = db.Column(db.Integer, nullable=True)
    project_id = db.Column(db.Integer, db.ForeignKey('project.pid'), nullable=False)

    project = db.relationship('Project', backref='networks')







from sqlalchemy import UniqueConstraint

class Horario(db.Model):
    __tablename__ = 'horarios'

    id_horario = db.Column(db.Integer, primary_key=True)
    nombre = db.Column(db.String(60), nullable=False)
    pid = db.Column(db.Integer, nullable=False)
    hora_inicio = db.Column(db.Time, nullable=False)
    hora_fin = db.Column(db.Time, nullable=False)
    tiempo_extra_inicio = db.Column(db.Integer)
    tiempo_extra_fin = db.Column(db.Integer)
    iluminacion_servicio = db.Column(db.Boolean, default=False)
    
    franjas_luz = db.relationship('FranjaLuzServicio', backref='horario', cascade='all, delete-orphan', passive_deletes=True)

    __table_args__ = (
        UniqueConstraint('pid', 'nombre', name='uix_pid_nombre'),
    )


class FranjaLuzServicio(db.Model):
    __tablename__ = 'franja_luz_servicio'
    
    id_franja = db.Column(db.Integer, primary_key=True)
    id_horario = db.Column(
        db.Integer,
        db.ForeignKey('horarios.id_horario', ondelete='CASCADE'),
        nullable=False
    )
    hora_inicio = db.Column(db.Time, nullable=False)
    hora_fin = db.Column(db.Time, nullable=False)


class CalendarDate(db.Model):
    __tablename__ = 'calendar_dates'

    id = db.Column(db.Integer, primary_key=True)
    pid = db.Column(db.Integer, nullable=False)
    date = db.Column(db.Date, nullable=False)

    # Clave única compuesta: pid + date
    __table_args__ = (
        db.UniqueConstraint('pid', 'date', name='uq_pid_date'),
    )

    # Asociaciones opcionales a horarios por jerarquía
    horario_por_ano = db.Column(db.Integer, db.ForeignKey('horarios.id_horario'), nullable=True)
    horario_por_mes = db.Column(db.Integer, db.ForeignKey('horarios.id_horario'), nullable=True)
    horario_por_semana = db.Column(db.Integer, db.ForeignKey('horarios.id_horario'), nullable=True)
    horario_por_dia_semana = db.Column(db.Integer, db.ForeignKey('horarios.id_horario'), nullable=True)
    horario_por_dia_anual = db.Column(db.Integer, db.ForeignKey('horarios.id_horario'), nullable=True)

    # Relaciones con los modelos Horario
    horario_ano = db.relationship('Horario', foreign_keys=[horario_por_ano])
    horario_mes = db.relationship('Horario', foreign_keys=[horario_por_mes])
    horario_semana = db.relationship('Horario', foreign_keys=[horario_por_semana])
    horario_dia_semana = db.relationship('Horario', foreign_keys=[horario_por_dia_semana])
    horario_dia_anual = db.relationship('Horario', foreign_keys=[horario_por_dia_anual])

class AsignacionMensual(db.Model):
    __tablename__ = 'asignaciones_mensuales'

    id = Column(Integer, primary_key=True, autoincrement=True)
    pid = Column(Integer, nullable=False)
    mes = Column(SmallInteger, nullable=False)
    anio = Column(SmallInteger, nullable=True)
    id_horario = Column(Integer, ForeignKey('horarios.id_horario'))

    __table_args__ = (
        UniqueConstraint('pid', 'mes', name='uq_pid_mes'),
    )


class AsignacionSemanal(db.Model):
    __tablename__ = 'asignaciones_semanales'

    id = Column(Integer, primary_key=True, autoincrement=True)
    pid = Column(Integer, nullable=False)
    dia_semana = Column(SmallInteger, nullable=False)  # 0 = lunes, 6 = domingo
    id_horario = Column(Integer, ForeignKey('horarios.id_horario'))

    __table_args__ = (
        UniqueConstraint('pid', 'dia_semana', name='uq_pid_dia_semana'),
    )


class AsignacionDiaria(db.Model):
    __tablename__ = 'asignaciones_diarias'

    id = Column(Integer, primary_key=True, autoincrement=True)
    pid = Column(Integer, nullable=False)
    fecha = Column(Date, nullable=False)
    id_horario = Column(Integer, ForeignKey('horarios.id_horario'))

    __table_args__ = (
        UniqueConstraint('pid', 'fecha', name='uq_pid_fecha'),
    )

