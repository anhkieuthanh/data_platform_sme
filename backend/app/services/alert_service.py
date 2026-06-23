import os
import html
from datetime import datetime
import trino.dbapi as trino_api
from sqlalchemy.orm import Session
from app.models.data_alert import DataAlertModel
from app.services.telegram_service import send_telegram_alert

TRINO_HOST = os.getenv("TRINO_HOST", "trino")
TRINO_PORT = int(os.getenv("TRINO_PORT", "8080"))

class AlertService:
    @staticmethod
    def evaluate_condition(value: float, condition: str, threshold: float) -> bool:
        """Evaluate comparison condition between actual value and threshold value."""
        if condition == "lt":
            return value < threshold
        elif condition == "gt":
            return value > threshold
        elif condition == "eq":
            return value == threshold
        elif condition == "ne":
            return value != threshold
        elif condition == "lte":
            return value <= threshold
        elif condition == "gte":
            return value >= threshold
        return False

    @staticmethod
    def get_condition_symbol(condition: str) -> str:
        """Convert condition name to standard math symbols for alert formatting."""
        symbols = {
            "lt": "<",
            "gt": ">",
            "eq": "=",
            "ne": "!=",
            "lte": "<=",
            "gte": ">="
        }
        return symbols.get(condition, condition)

    @staticmethod
    def check_alert(alert: DataAlertModel, db: Session) -> dict:
        """Run the SQL query on Trino, compare result with threshold, and trigger Telegram if matched."""
        if not alert.is_active:
            return {"triggered": False, "message": "Alert is inactive"}

        print(f"[Alert-Service] Checking alert rule '{alert.name}' (ID: {alert.id})...")
        conn = None
        cursor = None
        try:
            # Connect to Trino
            conn = trino_api.connect(
                host=TRINO_HOST,
                port=TRINO_PORT,
                user="admin",
                catalog="catalog_iceberg"
            )
            cursor = conn.cursor()
            
            # Execute query
            cursor.execute(alert.sql_query)
            rows = cursor.fetchall()
            
            if not rows or not rows[0] or rows[0][0] is None:
                actual_value = 0.0
            else:
                try:
                    actual_value = float(rows[0][0])
                except Exception:
                    actual_value = 0.0
            
            # Evaluate condition
            triggered = AlertService.evaluate_condition(
                actual_value,
                alert.threshold_condition,
                alert.threshold_value
            )
            
            if triggered:
                # Format Telegram warning message
                symbol = AlertService.get_condition_symbol(alert.threshold_condition)
                
                tenant_map = {
                    "default": "SME Default Corp",
                    "tenant_a": "SME Corporation A",
                    "tenant_b": "SME Corporation B"
                }
                tenant_full_name = tenant_map.get(alert.tenant_id, alert.tenant_id)
                
                escaped_query = html.escape(alert.sql_query)
                escaped_symbol = html.escape(symbol)
                
                telegram_msg = (
                    f"🔔 <b>[CẢNH BÁO DỮ LIỆU TỰ ĐỘNG]</b>\n\n"
                    f"🏢 <b>Doanh nghiệp:</b> {tenant_full_name} (ID: {alert.tenant_id})\n"
                    f"📌 <b>Chỉ số:</b> {alert.name}\n"
                    f"📊 <b>Kết quả thực tế:</b> <code>{actual_value}</code>\n"
                    f"⚠️ <b>Điều kiện kích hoạt:</b> {escaped_symbol} {alert.threshold_value}\n\n"
                    f"🔍 <b>Truy vấn SQL thực thi:</b>\n"
                    f"<code>{escaped_query}</code>"
                )
                
                # Send to Telegram
                send_success = send_telegram_alert(telegram_msg, chat_id=alert.telegram_chat_id)
                
                # Update last triggered timestamp
                alert.last_triggered_at = datetime.utcnow()
                db.commit()
                
                return {
                    "triggered": True,
                    "actual_value": actual_value,
                    "telegram_sent": send_success,
                    "message": "Alert triggered and notification sent successfully."
                }
            
            return {
                "triggered": False,
                "actual_value": actual_value,
                "message": "Condition not met. No alert sent."
            }

        except Exception as e:
            print(f"[Alert-Service] Error executing alert '{alert.name}': {str(e)}")
            return {
                "triggered": False,
                "error": str(e),
                "message": f"Execution error: {str(e)}"
            }
        finally:
            if cursor:
                cursor.close()
            if conn:
                conn.close()

    @staticmethod
    def check_all_active_alerts(db: Session) -> dict:
        """Fetch all active alerts across all tenants and evaluate them."""
        active_alerts = db.query(DataAlertModel).filter(DataAlertModel.is_active == True).all()
        results = []
        triggered_count = 0
        
        for alert in active_alerts:
            res = AlertService.check_alert(alert, db)
            res["alert_id"] = alert.id
            res["alert_name"] = alert.name
            res["tenant_id"] = alert.tenant_id
            results.append(res)
            if res.get("triggered"):
                triggered_count += 1
                
        return {
            "total_checked": len(active_alerts),
            "triggered_count": triggered_count,
            "results": results
        }
