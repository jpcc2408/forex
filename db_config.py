# db_config.py
import psycopg2
from psycopg2.extras import DictCursor
from contextlib import contextmanager
import logging

# Configuración de la base de datos
DB_CONFIG = {
    'dbname': 'forex_data',
    'user': 'postgres',
    'password': 'Javilda2408',
    'host': 'localhost',
    'port': '5432'
}

@contextmanager
def get_db_connection():
    """Crea una conexión a la base de datos usando context manager"""
    conn = None
    try:
        conn = psycopg2.connect(**DB_CONFIG)
        yield conn
    except Exception as e:
        logging.error(f"Error de conexión a BD: {str(e)}")
        raise
    finally:
        if conn is not None:
            conn.close()

def insert_forex_price(timestamp, price, symbol='EURUSD-OTC'):
    """Inserta un nuevo precio en la base de datos"""
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                INSERT INTO forex_prices (timestamp, symbol, price)
                VALUES (%s, %s, %s)
            """, (timestamp, symbol, price))
            conn.commit()

def get_latest_price(symbol='EURUSD-OTC'):
    """Obtiene el último precio para un símbolo"""
    with get_db_connection() as conn:
        with conn.cursor(cursor_factory=DictCursor) as cur:
            cur.execute("""
                SELECT price, timestamp 
                FROM forex_prices 
                WHERE symbol = %s 
                ORDER BY timestamp DESC 
                LIMIT 1
            """, (symbol,))
            return cur.fetchone()

def get_price_history(symbol='EURUSD-OTC', limit=1000):
    """Obtiene el historial de precios"""
    with get_db_connection() as conn:
        with conn.cursor(cursor_factory=DictCursor) as cur:
            cur.execute("""
                SELECT timestamp, price
                FROM forex_prices
                WHERE symbol = %s
                ORDER BY timestamp DESC
                LIMIT %s
            """, (symbol, limit))
            return cur.fetchall()

def init_database():
    """Inicializa la base de datos y crea las tablas necesarias"""
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                CREATE TABLE IF NOT EXISTS forex_prices (
                    id SERIAL PRIMARY KEY,
                    timestamp TIMESTAMP NOT NULL,
                    symbol VARCHAR(20) NOT NULL,
                    price DECIMAL(10, 5) NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_forex_timestamp 
                    ON forex_prices(timestamp DESC);
            """)
            conn.commit()

if __name__ == "__main__":
    # Probar la conexión
    try:
        with get_db_connection() as conn:
            print("✓ Conexión exitosa a PostgreSQL")
            init_database()
            print("✓ Base de datos inicializada correctamente")
            
            # Probar consulta
            latest = get_latest_price()
            if latest:
                print(f"✓ Último precio: {latest['price']}")
            
            history = get_price_history(limit=5)
            print(f"✓ Registros históricos encontrados: {len(history)}")
            
    except Exception as e:
        print(f"✗ Error: {str(e)}")