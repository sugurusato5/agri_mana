import datetime
from peewee import (
    SqliteDatabase,
    Model,
    IntegerField,
    CharField,
    TextField,
    TimestampField,
    ForeignKeyField,
    DateField,
    FloatField,
)
from flask_login import UserMixin

db = SqliteDatabase("db.sqlite")


class User(UserMixin, Model):
    id = IntegerField(primary_key=True)
    name = CharField(unique=True)
    email = CharField(unique=True)
    password = TextField()
    latitude = FloatField(null=True)  # 緯度
    longitude = FloatField(null=True)  # 経度

    class Meta:
        database = db
        table_name = "users"


class Message(Model):
    id = IntegerField(primary_key=True)
    user = ForeignKeyField(User, backref="messages", on_delete="CASCADE")  # 参照先が削除された場合は削除する
    content = TextField()
    record_date = DateField(default=datetime.date.today)  # 記録日
    pub_date = TimestampField(default=datetime.datetime.now)
    reply_to = ForeignKeyField(
        "self", backref="messages", on_delete="CASCADE", null=True
    )  # 参照先が削除された場合は削除する nullを許容する

    class Meta:
        database = db
        table_name = "messages"


class PesticideRecord(Model):
    id = IntegerField(primary_key=True)
    user = ForeignKeyField(User, backref="pesticide_records", on_delete="CASCADE")
    pesticide_name = CharField(max_length=255)  # 農薬名
    active_ingredient = CharField(max_length=255, null=True)  # 有効成分
    target_crop = CharField(max_length=255)  # 対象作物
    target_pest = CharField(max_length=255, null=True)  # 対象病害虫
    application_date = DateField()  # 散布日
    amount_used = FloatField(null=True)  # 使用量
    unit = CharField(max_length=50, default="ml")  # 単位
    concentration = FloatField(null=True)  # 希釈倍率
    weather_condition = CharField(max_length=100, null=True)  # 天候条件
    notes = TextField(null=True)  # 備考
    created_at = TimestampField(default=datetime.datetime.now)

    class Meta:
        database = db
        table_name = "pesticide_records"


db.create_tables([User, Message, PesticideRecord])
db.pragma("foreign_keys", 1, permanent=True)  # on_deleteを動作させるオプション設定を追加
