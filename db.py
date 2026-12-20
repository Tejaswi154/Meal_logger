import sqlite3
DB_NAME = "macros.db"
def create_connection():
    return sqlite3.connect(DB_NAME)
def init_db():
    conn = create_connection()
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS daily_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            log_date DATE DEFAULT (DATE('now', 'localtime')),
            food_name TEXT NOT NULL,
            weight_g REAL NOT NULL,
            total_calories REAL NOT NULL,
            total_protein REAL NOT NULL,
            total_carbs REAL NOT NULL,
            total_fats REAL NOT NULL,
            total_fiber REAL NOT NULL
        )
    ''')
    conn.commit()
    conn.close()

def log_food_entry(food_name, weight_g, total_calories, total_protein, total_carbs, total_fats, total_fiber):
    conn = create_connection()
    cursor = conn.cursor()
    cursor.execute('''
        INSERT INTO daily_logs (food_name, weight_g, total_calories, total_protein, total_carbs, total_fats, total_fiber)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    ''', (food_name, weight_g, total_calories, total_protein, total_carbs, total_fats, total_fiber))
    conn.commit()
    conn.close()
def get_today_totals():
    conn = create_connection()
    cursor = conn.cursor()
    cursor.execute('''
        SELECT 
            COALESCE(SUM(total_calories), 0), 
            COALESCE(SUM(total_protein), 0), 
            COALESCE(SUM(total_carbs), 0), 
            COALESCE(SUM(total_fats), 0), 
            COALESCE(SUM(total_fiber), 0)
        FROM daily_logs
        WHERE log_date = DATE('now', 'localtime')
    ''')
    totals = cursor.fetchone()
    conn.close()
    return totals
if __name__ == "__main__":
    init_db()