from flask import Flask, render_template, request, redirect, flash, url_for, jsonify, send_file
from werkzeug.security import generate_password_hash, check_password_hash
from flask_login import LoginManager, login_user, logout_user, current_user, login_required
from config import User, Message, PesticideRecord
from peewee import IntegrityError
import sqlite3
import requests
import pandas as pd
import io
from datetime import datetime
from dotenv import load_dotenv
import os

load_dotenv(override=True)

API_KEY = os.environ.get("OPENAI_API_KEY")

app = Flask(__name__)
app.secret_key = "secret"  # 秘密鍵
login_manager = LoginManager()
login_manager.init_app(app)


# Flask-Loginがユーザー情報を取得するためのメソッド
@login_manager.user_loader
def load_user(user_id):
    return User.get_by_id(user_id)


# ログインしていないとアクセスできないページにアクセスがあった場合の処理
@login_manager.unauthorized_handler
def unauthorized_handler():
    return redirect(url_for("login"))


# ユーザー登録フォームの表示・登録処理
@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        if not request.form["name"] or not request.form["password"] or not request.form["email"]:
            flash("未入力の項目があります。")
            return redirect(request.url)
        if User.select().where(User.name == request.form["name"]):
            flash("その名前はすでに使われています。")
            return redirect(request.url)
        if User.select().where(User.email == request.form["email"]):
            flash("そのメールアドレスはすでに使われています。")
            return redirect(request.url)
        try:
            # ユーザー登録
            User.create(
                name=request.form["name"],
                email=request.form["email"],
                password=generate_password_hash(request.form["password"]),
                latitude=request.form.get("latitude"),
                longitude=request.form.get("longitude"),
            )

            user = User.select().where(User.email == request.form["email"]).first()
            if user is not None and check_password_hash(user.password, request.form["password"]):
            
                flash("ユーザー登録が完了しました！")
                login_user(user)
                flash(f"ようこそ！ {user.name} さん")
            return redirect(url_for("index"))
            # return render_template("register.html")
            # return render_template(url_for("index"))
        except IntegrityError as e:
            flash(f"{e}")
    return render_template("register.html")


# ログインフォームの表示・ログイン処理
@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        # データの検証
        if not request.form["password"] or not request.form["email"]:
            flash("未入力の項目があります。")
            return redirect(request.url)

        # ここでユーザーを認証し、OKならログインする
        user = User.select().where(User.email == request.form["email"]).first()
        if user is not None and check_password_hash(user.password, request.form["password"]):
            login_user(user)
            flash(f"ようこそ！ {user.name} さん")
            return redirect(url_for("index"))
        # NGならフラッシュメッセージを設定
        flash("認証に失敗しました")
    return render_template("login.html")


# ログアウト処理
@app.route("/logout")
@login_required
def logout():
    logout_user()
    flash("ログアウトしました！")
    return redirect(url_for("index"))


@app.route("/unregister")
@login_required
def unregister():
    current_user.delete_instance()
    logout_user()
    return redirect(url_for("index"))


# メッセージ登録フォームの表示・投稿・一覧表示
@app.route("/", methods=["GET", "POST"])
def index():
    if request.method == "POST" and current_user.is_authenticated:
        # 日付データの取得と処理
        record_date_str = request.form.get("record_date")
        if record_date_str:
            from datetime import datetime

            record_date = datetime.strptime(record_date_str, "%Y-%m-%d").date()
        else:
            from datetime import date

            record_date = date.today()

        Message.create(user=current_user, content=request.form["content"], record_date=record_date)
    messages = (
        Message.select()
        # .where( Message.reply_to.is_null(True))
        .where(Message.user == current_user).order_by(
            Message.record_date.desc(), Message.pub_date.desc(), Message.id.desc()
        )
    )

    return render_template("index.html", messages=messages)


# メッセージ削除
@app.route("/messages/<message_id>/delete/", methods=["POST"])
@login_required
def delete(message_id):
    if Message.select().where((Message.id == message_id) & (Message.user == current_user)).first():
        Message.delete_by_id(message_id)
    else:
        flash("無効な操作です")
    return redirect(url_for("index"))


# 農薬記録ページの表示・投稿・一覧表示
@app.route("/pesticide", methods=["GET", "POST"])
@login_required
def pesticide():
    if request.method == "POST":
        # 日付データの取得と処理
        application_date_str = request.form.get("application_date")
        if application_date_str:
            from datetime import datetime

            application_date = datetime.strptime(application_date_str, "%Y-%m-%d").date()
        else:
            from datetime import date

            application_date = date.today()

        # 数値フィールドの処理
        amount_used = request.form.get("amount_used")
        concentration = request.form.get("concentration")

        PesticideRecord.create(
            user=current_user,
            pesticide_name=request.form["pesticide_name"],
            active_ingredient=request.form.get("active_ingredient") or None,
            target_crop=request.form["target_crop"],
            target_pest=request.form.get("target_pest") or None,
            application_date=application_date,
            amount_used=float(amount_used) if amount_used else None,
            unit=request.form.get("unit", "ml"),
            concentration=float(concentration) if concentration else None,
            weather_condition=request.form.get("weather_condition") or None,
            notes=request.form.get("notes") or None,
        )
        flash("農薬記録を作成しました！")

    records = (
        PesticideRecord.select()
        .where(PesticideRecord.user == current_user)
        .order_by(PesticideRecord.application_date.desc(), PesticideRecord.created_at.desc())
    )
    return render_template("pesticide.html", records=records)


# 農薬記録削除
@app.route("/pesticide/<record_id>/delete/", methods=["POST"])
@login_required
def delete_pesticide(record_id):
    record = (
        PesticideRecord.select()
        .where((PesticideRecord.id == record_id) & (PesticideRecord.user == current_user))
        .first()
    )

    if record:
        record.delete_instance()
        flash("農薬記録を削除しました")
    else:
        flash("無効な操作です")

    return redirect(url_for("pesticide"))


# 検索結果から農薬記録を作成
@app.route("/create_pesticide_record", methods=["POST"])
@login_required
def create_pesticide_record():
    try:
        data = request.get_json()

        # 日付データの取得と処理
        application_date_str = data.get("application_date")
        if application_date_str:
            from datetime import datetime

            application_date = datetime.strptime(application_date_str, "%Y-%m-%d").date()
        else:
            from datetime import date

            application_date = date.today()

        # 農薬記録を作成
        PesticideRecord.create(
            user=current_user,
            pesticide_name=data["pesticide_name"],
            active_ingredient=data.get("active_ingredient", ""),
            target_crop=data["target_crop"],
            target_pest=data.get("target_pest", ""),
            application_date=application_date,
            amount_used=float(data["amount_used"]) if data.get("amount_used") else None,
            unit=data.get("unit", "ml"),
            concentration=float(data["concentration"]) if data.get("concentration") else None,
            weather_condition=data.get("weather_condition", ""),
            notes=data.get("notes", ""),
        )

        return jsonify({"success": True, "message": "農薬記録を作成しました！"})

    except Exception as e:
        return jsonify({"success": False, "message": f"エラーが発生しました: {str(e)}"})


def get_wagri_details(registration_number):
    url = f"https://api.wagri.net/API/Public/AgriculturalChemical/Get/{registration_number}"
    headers = {"X-Authorization": "YOUR_ACCESS_TOKEN"}  # ←WAGRIで取得したトークン
    response = requests.get(url, headers=headers)
    if response.status_code == 200:
        return response.json()
    else:
        return {"error": f"取得失敗: {response.status_code}"}


# 農薬データのエクセルダウンロード
# @app.route("/download_noyaku_excel")
# def download_noyaku_excel():
#     try:
#         # SQLite からデータを取得
#         conn = sqlite3.connect("db.sqlite")
#         df = pd.read_sql_query("SELECT * FROM pesticide_records", conn)
#         conn.close()

#         # メモリ上にExcelファイルを作成
#         output = io.BytesIO()
#         with pd.ExcelWriter(output, engine="openpyxl") as writer:
#             df.to_excel(writer, index=False, sheet_name="noyaku_data")

#         output.seek(0)  # ファイル先頭に戻す

#         # ダウンロードレスポンスを返す
#         return send_file(
#             output,
#             as_attachment=True,
#             download_name="noyaku_data.xlsx",
#             mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
#         )

#     except Exception as e:
#         return f"エラーが発生しました: {e}"


# @app.route("/")
# def index():
#     return render_template("index.html")


# 散布記録をエクセルでダウンロード（特定のカラムを指定）
@app.route("/export_noyaku_excel/<int:user_id>")
def export_noyaku_excel(user_id):
    try:
        # ✅ エクスポートしたいカラムを指定
        selected_columns = ["pesticide_name", "application_date", "target_crop"]
        columns_str = ", ".join(selected_columns)

        conn = sqlite3.connect("db.sqlite")
        df = pd.read_sql_query(
            f"SELECT {columns_str} FROM pesticide_records WHERE user_id = ?;", conn, params=(user_id,)
        )
        conn.close()

        # ✅ Excel作成（メモリ上）
        output = io.BytesIO()
        with pd.ExcelWriter(output, engine="openpyxl") as writer:
            df.to_excel(writer, index=False, sheet_name="noyaku_data")
        output.seek(0)

        filename = f"noyaku_export_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx"

        return send_file(
            output,
            as_attachment=True,
            download_name=filename,
            mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )

    except Exception as e:
        return f"エクスポートエラー: {e}", 500


@app.route("/pesticide_search", methods=["GET", "POST"])
def pesticide_search():
    search_results = []
    search_query = ""

    if request.method == "POST":
        search_query = request.form["keyword"].strip()
        conn = sqlite3.connect("db.sqlite")
        conn.row_factory = sqlite3.Row  # 🔹 結果を辞書形式で扱う
        cursor = conn.cursor()

        cursor.execute(
            """
            SELECT 
                登録番号 AS registration_number,
                農薬の種類 AS pesticide_type,
                農薬の名称 AS name,
                正式名称 AS official_name,
                有効成分 AS active_ingredient,
                総使用回数における有効成分 AS active_use_ratio,
                濃度 AS concentration,
                混合数 AS mixture_count,
                用途 AS purpose,
                剤型名 AS formulation,
                登録年月日 AS registration_date
            FROM noyaku
            WHERE 農薬の名称 LIKE '%' || :keyword || '%'
                OR 有効成分 LIKE '%' || :keyword || '%'
                OR 用途 LIKE '%' || :keyword || '%'
                OR 農薬の種類 LIKE '%' || :keyword || '%'
                OR 正式名称 LIKE '%' || :keyword || '%';
            """,
            {"keyword": search_query},
        )
        search_results = cursor.fetchall()
        conn.close()

    return render_template(
        "pesticide_search.html",
        search_results=search_results,
        search_query=search_query,
    )


# csvファイルをマイグレ
def migrate_csv_to_db():
    try:
        # CSVファイルのパス（プロジェクト内にあるもの）
        with open("noyaku.csv", "r", encoding="utf-8", errors="ignore") as f:
            df = pd.read_csv(f, sep=",")
        # SQLiteに保存
        conn = sqlite3.connect("db.sqlite")
        df.to_sql("noyaku", conn, if_exists="replace", index=False)
        conn.close()
        print("CSVからデータベースへのマイグレート成功！")
    except Exception as e:
        print(f"マイグレート失敗: {e}")


# # Flask起動時に実行
# migrate_csv_to_db()


# 天気情報取得関数
def get_weather(lat, lon):
    if not lat or not lon:
        return {"error": "座標がありません"}
    url = "https://api.openweathermap.org/data/2.5/weather"
    params = {"lat": lat, "lon": lon, "appid": API_KEY, "units": "metric", "lang": "ja"}
    r = requests.get(url, params=params)
    if r.status_code == 200:
        data = r.json()
        return {
            "temperature": data["main"]["temp"],
            "description": data["weather"][0]["description"],
            "humidity": data["main"]["humidity"],
            "wind_speed": data["wind"]["speed"],
        }
    else:
        return {"error": "天気情報取得失敗"}


# 天気表示ルート
@app.route("/weather/<int:user_id>")
def show_weather(user_id):
    user = User.get_or_none(User.id == user_id)
    if not user:
        return "ユーザーが存在しません"

    weather = get_weather(user.latitude, user.longitude)
    return render_template("weather.html", user=user, weather=weather)


# @app.route("/")
# def index():
#     return render_template("index.html")


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=8000, debug=True)
