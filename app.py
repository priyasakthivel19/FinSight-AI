import os
from datetime import date
import mysql.connector
from dotenv import load_dotenv
from flask import Flask, render_template, request, redirect
from sklearn.linear_model import LinearRegression

load_dotenv()

app = Flask(__name__,
            template_folder="frontend/templates",
            static_folder="frontend/static")

def get_db():
    return mysql.connector.connect(
        host="localhost",
        user="root",
        password=os.getenv("DB_PASSWORD"),
        database="finsight_ai")

def predict_expense(monthly):
    this_month = date.today().strftime("%Y-%m")
    past = [int(row[2]) for row in monthly if row[0] < this_month]
    if len(past) < 3:
        return None
    x = [[i] for i in range(len(past))]
    model = LinearRegression()
    model.fit(x, past)
    next_value = model.predict([[len(past) + 1]])[0]
    return max(0, round(next_value))
def find_unusual(history):
    unusual = []
    for txn_id, txn_date, category, amount, kind in history:
        others = sorted(row[3] for row in history
                        if row[2] == category and row[0] != txn_id)
        if kind == "expense" and len(others) >= 3:
            usual = others[len(others) // 2]
            if amount > 2 * usual:
                unusual.append(txn_id)
    return unusual
@app.route("/")
def home():
    db = get_db()
    cursor = db.cursor()
    cursor.execute("""SELECT type, category, SUM(amount)
                      FROM transactions
                      WHERE DATE_FORMAT(txn_date, '%Y-%m')
                            = DATE_FORMAT(CURDATE(), '%Y-%m')
                      GROUP BY type, category""")
    rows = cursor.fetchall()

    cursor.execute("""SELECT DATE_FORMAT(txn_date, '%Y-%m') AS month,
                             SUM(IF(type = 'income', amount, 0)),
                             SUM(IF(type = 'expense', amount, 0))
                      FROM transactions
                      GROUP BY month
                      ORDER BY month""")
    monthly = cursor.fetchall()

    cursor.execute("""SELECT transaction_id, txn_date, category, amount, type
                      FROM transactions
                      ORDER BY txn_date DESC, transaction_id DESC""")
    history = cursor.fetchall()
    db.close()

    income = 0
    categories = dict.fromkeys(
        ["Rent", "Food", "Travel", "Shopping", "Others"], 0)
    for kind, category, total in rows:
        if kind == "income":
            income += int(total)
        else:
            categories[category] = int(total)

    expenses = sum(categories.values())
    savings = income - expenses
    rate = round(savings / income * 100) if income else 0

    months = [row[0] for row in monthly]
    monthly_income = [int(row[1]) for row in monthly]
    monthly_expense = [int(row[2]) for row in monthly]

    return render_template("dashboard.html", income=income,
                           expenses=expenses, savings=savings,
                           rate=rate, categories=categories,
                           history=history, months=months,
                           monthly_income=monthly_income,
                           monthly_expense=monthly_expense,
                           prediction=predict_expense(monthly),
                           unusual=find_unusual(history))

@app.route("/add", methods=["POST"])
def add():
    db = get_db()
    cursor = db.cursor()
    cursor.execute("""INSERT INTO transactions
                      (type, category, amount, txn_date)
                      VALUES ('expense', %s, %s, CURDATE())""",
                   (request.form["category"], int(request.form["amount"])))
    db.commit()
    db.close()
    return redirect("/")

@app.route("/delete/<int:txn_id>", methods=["POST"])
def delete(txn_id):
    db = get_db()
    cursor = db.cursor()
    cursor.execute("DELETE FROM transactions WHERE transaction_id = %s",
                   (txn_id,))
    db.commit()
    db.close()
    return redirect("/")

if __name__ == "__main__":
    app.run(debug=True)