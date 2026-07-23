import http.client, ssl, os, sys, json, time, queue, threading, re, zlib, base64, io, zipfile, tempfile, shutil
from flask import Flask, request, jsonify
from werkzeug.serving import run_simple
import requests, urllib3
from PIL import Image, ImageDraw
import pillow_heif
from PyQt5.QtWidgets import (QApplication,QWidget,QPushButton,QLineEdit,QLabel,QProgressBar,QTableWidget,QVBoxLayout,QHeaderView,QTableWidgetItem,QMenu,QHBoxLayout,QSizePolicy,QTextEdit,QFrame,QAbstractItemView,QComboBox,QSpinBox,QDialog,QCheckBox,QInputDialog,QMessageBox,QFileDialog,QStackedWidget,QScrollArea,QSplitter)
from PyQt5.QtCore import (QObject,QEvent,QThread,pyqtSignal,Qt,QTimer,QRectF,QVariantAnimation,QEasingCurve,QPoint,QSize,QPropertyAnimation,pyqtProperty,QUrl)
from PyQt5.QtGui import (QTextCursor,QIntValidator,QColor,QPainter,QLinearGradient,QPixmap,QIcon,QBrush,QCursor,QDesktopServices)
import sqlite3
from openai import OpenAI

锁=threading.Lock()
AI并发数=1
提取对象名称="Product"
API_KEY=""
ARK_BASE_URL="https://ark.cn-beijing.volces.com/api/v3"
ARK_VISION_MODEL="doubao-seed-1-6-vision-250815"
图片接收器实例=None
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
默认图生图AI提示词模板='为里面的图案生成新的提示词内容，我会放在其他ai里面去图生图，要求主体动作不能一摸一样，风格不能一摸一样，元素不能一摸一样，表情不能一摸一样,元素ai感不能太重和太科技与玄幻感，整体不能和原图相似度高于百分之30'+",并严格以json格式返回，格式参考{isViolation:False, reason:'莫奈风格的睡莲'}"
ssl._create_default_https_context=ssl._create_unverified_context
pillow_heif.register_heif_opener()
class 数据库连接:
    def __init__(self, db_name):
        self.db_name = f"{db_name}.db"
        os.makedirs("Database", exist_ok=True)
        self.db_path = os.path.join("Database", f"{db_name}.db")
        self._connections = {}
        self._cursors = {}
        self._lock = threading.RLock()
        self.初始化数据库表()

    def 初始化数据库表(self):
        try:
            with sqlite3.connect(self.db_path, check_same_thread=False, timeout=30) as conn:
                conn.execute("""
                    CREATE TABLE IF NOT EXISTS inventory (
                        product_id TEXT PRIMARY KEY,
                        field1 TEXT,
                        field2 TEXT,
                        field3 TEXT,
                        field4 TEXT,
                        field5 TEXT
                    )
                """)
                try:
                    conn.execute("ALTER TABLE api_config ADD COLUMN user_enabled INTEGER DEFAULT 1")
                except:
                    pass
                conn.commit()
        except Exception as e:
            print("初始化数据库失败:", e)

    def _get_connection(self):
        thread_id = threading.get_ident()
        with self._lock:
            if thread_id not in self._connections:
                conn = sqlite3.connect(self.db_path, check_same_thread=False, timeout=30)
                try:
                    conn.execute("PRAGMA journal_mode=WAL")
                    conn.execute("PRAGMA synchronous=NORMAL")
                    conn.execute("PRAGMA busy_timeout=30000")
                except:
                    pass
                self._connections[thread_id] = conn
                self._cursors[thread_id] = conn.cursor()
            return self._connections[thread_id], self._cursors[thread_id]

    def 增加(self, product_id, field1=None, field2=None, field3=None, field4=None, field5=None):
        try:
            if product_id is None:
                return False, "product_id不能为空"
            product_id = str(product_id)
            conn, cursor = self._get_connection()
            try:
                cursor.execute(
                    """INSERT INTO inventory (product_id, field1, field2, field3, field4, field5)
                       VALUES (?, ?, ?, ?, ?, ?)""",
                    (product_id, field1, field2, field3, field4, field5)
                )
                conn.commit()
                return True, f"成功添加: {product_id}"
            except sqlite3.IntegrityError:
                return False, f"{product_id} 已存在"
            except sqlite3.OperationalError as e:
                if "database is locked" in str(e).lower():
                    for _ in range(5):
                        try:
                            time.sleep(0.15)
                            cursor.execute(
                                """INSERT INTO inventory (product_id, field1, field2, field3, field4, field5)
                                   VALUES (?, ?, ?, ?, ?, ?)""",
                                (product_id, field1, field2, field3, field4, field5)
                            )
                            conn.commit()
                            return True, f"成功添加: {product_id}"
                        except sqlite3.IntegrityError:
                            return False, f"{product_id} 已存在"
                        except:
                            pass
                    return False, f"数据库繁忙，添加失败: {product_id}"
                raise
        except Exception as e:
            return False, str(e)

    def 保存或更新(self, product_id, field1=None, field2=None, field3=None, field4=None, field5=None):
        try:
            if product_id is None:
                return False, "product_id不能为空"
            product_id = str(product_id)
            conn, cursor = self._get_connection()
            cursor.execute(
                """INSERT INTO inventory (product_id, field1, field2, field3, field4, field5)
                   VALUES (?, ?, ?, ?, ?, ?)
                   ON CONFLICT(product_id) DO UPDATE SET
                        field1=excluded.field1,
                        field2=excluded.field2,
                        field3=excluded.field3,
                        field4=excluded.field4,
                        field5=excluded.field5
                """,
                (product_id, field1, field2, field3, field4, field5)
            )
            conn.commit()
            return True, f"已保存: {product_id}"
        except Exception as e:
            return False, str(e)

    def 查询字段(self, product_id, field_name=None):
        try:
            if product_id is None:
                return False, "product_id不能为空"
            product_id = str(product_id)
            _, cursor = self._get_connection()
            if field_name:
                if field_name not in ["product_id", "field1", "field2", "field3", "field4", "field5"]:
                    return None, f"字段名 {field_name} 不存在"
                cursor.execute(f"SELECT {field_name} FROM inventory WHERE product_id = ?", (product_id,))
                result = cursor.fetchone()
                return (True, result[0]) if result else (False, f"{product_id} 不存在")
            cursor.execute("SELECT * FROM inventory WHERE product_id = ?", (product_id,))
            result = cursor.fetchone()
            if result:
                return True, {
                    "product_id": result[0],
                    "field1": result[1],
                    "field2": result[2],
                    "field3": result[3],
                    "field4": result[4],
                    "field5": result[5]
                }
            return False, f"{product_id} 不存在"
        except Exception as e:
            return False, str(e)

    def 更新字段(self, product_id, field_name, new_value):
        try:
            if field_name not in ["product_id", "field1", "field2", "field3", "field4", "field5"]:
                return False, f"字段名 {field_name} 不存在"
            if field_name == "product_id":
                return False, "请使用更新方法修改product_id"
            conn, cursor = self._get_connection()
            cursor.execute(f"UPDATE inventory SET {field_name} = ? WHERE product_id = ?", (new_value, str(product_id)))
            conn.commit()
            return (True, f"成功更新: {product_id}") if cursor.rowcount > 0 else (False, f"{product_id} 不存在")
        except Exception as e:
            return False, str(e)

    def 删除(self, product_id):
        try:
            conn, cursor = self._get_connection()
            cursor.execute("DELETE FROM inventory WHERE product_id = ?", (str(product_id),))
            conn.commit()
            return (True, f"成功删除: {product_id}") if cursor.rowcount > 0 else (False, f"{product_id} 不存在")
        except Exception as e:
            return False, str(e)

    def 更新(self, old_id, new_id):
        try:
            if self.是否存在(new_id) and str(new_id) != str(old_id):
                return False, f"新ID {new_id} 已存在"
            conn, cursor = self._get_connection()
            cursor.execute("UPDATE inventory SET product_id = ? WHERE product_id = ?", (str(new_id), str(old_id)))
            conn.commit()
            return (True, f"成功更新: {old_id} -> {new_id}") if cursor.rowcount > 0 else (False, f"{old_id} 不存在")
        except Exception as e:
            return False, str(e)

    def 是否存在(self, product_id):
        try:
            if product_id is None:
                return False
            _, cursor = self._get_connection()
            cursor.execute("SELECT 1 FROM inventory WHERE product_id = ?", (str(product_id),))
            return cursor.fetchone() is not None
        except:
            return False

    def 全部数据(self):
        try:
            _, cursor = self._get_connection()
            cursor.execute("SELECT * FROM inventory ORDER BY product_id")
            return [
                {
                    "product_id": row[0],
                    "field1": row[1],
                    "field2": row[2],
                    "field3": row[3],
                    "field4": row[4],
                    "field5": row[5]
                }
                for row in cursor.fetchall()
            ]
        except:
            return []

    def 清空(self):
        try:
            conn, cursor = self._get_connection()
            cursor.execute("DELETE FROM inventory")
            conn.commit()
            return True, "已清空所有数据"
        except Exception as e:
            return False, str(e)

    def 关闭连接(self):
        try:
            with self._lock:
                for cursor in list(getattr(self, "_cursors", {}).values()):
                    try:
                        cursor.close()
                    except:
                        pass
                for conn in list(getattr(self, "_connections", {}).values()):
                    try:
                        conn.close()
                    except:
                        pass
                self._connections.clear()
                self._cursors.clear()
        except:
            pass
产品ID数据库 = 数据库连接("产品id")
配置数据库 = 数据库连接("系统配置")
class API配置数据库:
    def __init__(self):
        os.makedirs("Database",exist_ok=True)
        self.db_path=os.path.join("Database","API配置.db")
        self.lock=threading.RLock()
        self.init_db()

    def init_db(self):
        """初始化/迁移 API Key 数据库。
        旧版 Database/API配置.db 已存在时可能没有 user_enabled 字段，
        所以每次启动都检查字段并自动补齐。
        """
        with self.lock:
            with sqlite3.connect(self.db_path,check_same_thread=False,timeout=30) as conn:
                conn.execute("""
                    CREATE TABLE IF NOT EXISTS api_config(
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        name TEXT,
                        api_key TEXT UNIQUE,
                        concurrent_num INTEGER DEFAULT 1,
                        enabled INTEGER DEFAULT 0,
                        remain INTEGER DEFAULT 0,
                        status TEXT DEFAULT '未检测',
                        user_enabled INTEGER DEFAULT 1
                    )
                """)

                cur=conn.cursor()
                cur.execute("PRAGMA table_info(api_config)")
                cols={row[1] for row in cur.fetchall()}

                migrations=[
                    ("name","ALTER TABLE api_config ADD COLUMN name TEXT"),
                    ("api_key","ALTER TABLE api_config ADD COLUMN api_key TEXT"),
                    ("concurrent_num","ALTER TABLE api_config ADD COLUMN concurrent_num INTEGER DEFAULT 1"),
                    ("enabled","ALTER TABLE api_config ADD COLUMN enabled INTEGER DEFAULT 0"),
                    ("remain","ALTER TABLE api_config ADD COLUMN remain INTEGER DEFAULT 0"),
                    ("status","ALTER TABLE api_config ADD COLUMN status TEXT DEFAULT '未检测'"),
                    ("user_enabled","ALTER TABLE api_config ADD COLUMN user_enabled INTEGER DEFAULT 1"),
                ]
                for col,sql in migrations:
                    if col not in cols:
                        try:
                            conn.execute(sql)
                        except Exception as e:
                            print(f"API配置数据库字段迁移失败 {col}: {e}")

                # 老数据默认允许手动启用；实际是否可用仍由余额>=设置阈值决定
                try:
                    conn.execute("UPDATE api_config SET user_enabled=1 WHERE user_enabled IS NULL")
                    conn.execute("UPDATE api_config SET concurrent_num=1 WHERE concurrent_num IS NULL OR concurrent_num<1")
                    conn.execute("UPDATE api_config SET remain=0 WHERE remain IS NULL")
                    conn.execute("UPDATE api_config SET enabled=0 WHERE enabled IS NULL")
                    conn.execute("UPDATE api_config SET status='未检测' WHERE status IS NULL OR status=''")
                except Exception as e:
                    print("API配置数据库数据修复失败:",e)
                conn.commit()

    def all(self):
        try:
            self.init_db()
        except:
            pass
        with self.lock, sqlite3.connect(self.db_path,check_same_thread=False,timeout=30) as conn:
            cur=conn.cursor()
            cur.execute("SELECT id,name,api_key,concurrent_num,enabled,remain,status,user_enabled FROM api_config ORDER BY id")
            rows=cur.fetchall()
            return [
                {"id":r[0],"name":r[1] or "", "api_key":r[2] or "", "concurrent_num":max(1,int(r[3] or 1)),
                 "enabled":int(r[4] or 0), "remain":int(r[5] or 0), "status":r[6] or "", "user_enabled":int(r[7] if r[7] is not None else 1)}
                for r in rows
            ]

    def save(self, api_id, name, api_key, concurrent_num=1, enabled=0, remain=0, status="未检测", user_enabled=1):
        try:
            self.init_db()
        except:
            pass
        with self.lock, sqlite3.connect(self.db_path,check_same_thread=False,timeout=30) as conn:
            if api_id:
                conn.execute("""
                    UPDATE api_config SET name=?,api_key=?,concurrent_num=?,enabled=?,remain=?,status=?,user_enabled=? WHERE id=?
                """,(name,api_key,int(concurrent_num or 1),int(enabled or 0),int(remain or 0),status,int(user_enabled or 0),int(api_id)))
            else:
                conn.execute("""
                    INSERT OR IGNORE INTO api_config(name,api_key,concurrent_num,enabled,remain,status,user_enabled)
                    VALUES(?,?,?,?,?,?,?)
                """,(name,api_key,int(concurrent_num or 1),int(enabled or 0),int(remain or 0),status,int(user_enabled or 1)))
            conn.commit()

    def update_balance(self, api_id, remain, enabled, status, auto_disable_low=False):
        try:
            self.init_db()
        except:
            pass
        with self.lock, sqlite3.connect(self.db_path,check_same_thread=False,timeout=30) as conn:
            cur=conn.cursor()
            try:
                cur.execute("SELECT user_enabled FROM api_config WHERE id=?",(int(api_id),))
                row=cur.fetchone()
                user_enabled=int(row[0]) if row and row[0] is not None else 1
            except:
                user_enabled=1
            threshold=获取余额停用阈值()
            remain=int(remain or 0)
            if auto_disable_low and remain<threshold:
                user_enabled=0
            real_enabled=1 if (remain>=threshold and user_enabled==1 and int(enabled or 0)==1) else 0
            if remain<threshold:
                status=f"余额低于{threshold}，已停用" if auto_disable_low else "余额不足"
            elif user_enabled!=1:
                status="手动停用"
            conn.execute("UPDATE api_config SET remain=?,enabled=?,status=?,user_enabled=? WHERE id=?",(remain,real_enabled,status,int(user_enabled),int(api_id)))
            conn.commit()

    def set_user_enabled(self,api_id,user_enabled):
        try:
            self.init_db()
        except:
            pass
        with self.lock, sqlite3.connect(self.db_path,check_same_thread=False,timeout=30) as conn:
            cur=conn.cursor()
            cur.execute("SELECT remain,status FROM api_config WHERE id=?",(int(api_id),))
            row=cur.fetchone()
            remain=int(row[0] or 0) if row else 0
            status="正常" if remain>=获取余额停用阈值() and int(user_enabled)==1 else ("手动停用" if int(user_enabled)!=1 else "余额不足")
            enabled=1 if remain>=获取余额停用阈值() and int(user_enabled)==1 else 0
            conn.execute("UPDATE api_config SET user_enabled=?,enabled=?,status=? WHERE id=?",(int(user_enabled),enabled,status,int(api_id)))
            conn.commit()

    def delete(self, api_id):
        with self.lock, sqlite3.connect(self.db_path,check_same_thread=False,timeout=30) as conn:
            conn.execute("DELETE FROM api_config WHERE id=?",(int(api_id),))
            conn.commit()
API数据库=API配置数据库()
class API运行管理器(QObject):
    changed=pyqtSignal()

    def __init__(self):
        super().__init__()
        self.lock=threading.RLock()
        self.api_list=[]
        self.usage={}
        self.last_index=0
        self.refresh_from_db()

    def refresh_from_db(self):
        with self.lock:
            old_usage=dict(self.usage)
            self.api_list=API数据库.all()
            valid_ids={a["id"] for a in self.api_list}
            self.usage={aid:old_usage.get(aid,0) for aid in valid_ids}
        # 不在这里直接通知界面，避免后台线程刷新余额时跨线程更新UI导致闪退
        pass

    def get_total_balance(self):
        with self.lock:
            return sum(int(a.get("remain",0) or 0) for a in self.api_list)

    def get_enabled_apis_no_lock(self):
        return [
            a for a in self.api_list
            if int(a.get("enabled",0))==1
            and int(a.get("user_enabled",1))==1
            and int(a.get("remain",0) or 0)>=获取余额停用阈值()
            and bool(a.get("api_key"))
            and int(a.get("concurrent_num",1) or 1)>0
        ]

    def get_enabled_apis(self):
        with self.lock:
            return list(self.get_enabled_apis_no_lock())

    def get_enabled_count(self):
        return len(self.get_enabled_apis())

    def get_total_concurrency(self):
        with self.lock:
            return sum(max(1,int(a.get("concurrent_num",1) or 1)) for a in self.get_enabled_apis_no_lock())

    def get_running_count(self):
        with self.lock:
            return sum(int(v or 0) for v in self.usage.values())

    def get_slot_snapshot(self):
        with self.lock:
            arr=[]
            for api in self.get_enabled_apis_no_lock():
                aid=api["id"]
                used=int(self.usage.get(aid,0))
                limit=max(1,int(api.get("concurrent_num",1) or 1))
                arr.append({
                    "id":aid,
                    "name":api.get("name","未命名"),
                    "used":used,
                    "limit":limit,
                    "free":max(0,limit-used)
                })
            return arr

    def refresh_balances_async(self):
        threading.Thread(target=self.refresh_balances,daemon=True).start()

    def refresh_balances(self):
        for api in API数据库.all():
            key=(api.get("api_key") or "").strip()
            remain=0
            enabled=0
            status="无效Key"
            if key:
                try:
                    remain=int(json.loads(余额查询(key).run())["data"]["remainCoins"])
                    enabled=1 if remain>=获取余额停用阈值() else 0
                    status="正常" if remain>=获取余额停用阈值() else "余额不足"
                except Exception:
                    remain=0
                    enabled=0
                    status="查询失败"
            API数据库.update_balance(api["id"],remain,enabled,status)
        self.refresh_from_db()

    def acquire_batch(self,max_count):
        """一次性按每个API Key剩余并发槽位分配一批任务。
        返回列表：[api, api, api...]，长度最多 max_count。
        """
        result=[]
        with self.lock:
            apis=self.get_enabled_apis_no_lock()
            if not apis:
                return result

            # 从上次位置开始轮询，保证多个Key均匀分配
            n=len(apis)
            idx=self.last_index % n

            while len(result)<max_count:
                found=False
                for _ in range(n):
                    api=apis[idx]
                    idx=(idx+1)%n
                    aid=api["id"]
                    used=int(self.usage.get(aid,0))
                    limit=max(1,int(api.get("concurrent_num",1) or 1))
                    if used<limit:
                        self.usage[aid]=used+1
                        result.append(dict(api))
                        found=True
                        if len(result)>=max_count:
                            break
                if not found:
                    break

            self.last_index=idx
            return result

    def acquire_available_api(self):
        batch=self.acquire_batch(1)
        return batch[0] if batch else None

    def acquire_api(self,timeout=5):
        start=time.time()
        while True:
            api=self.acquire_available_api()
            if api:
                return api
            if timeout is not None and time.time()-start>timeout:
                return None
            time.sleep(0.05)

    def release_api(self,api):
        if not api:
            return
        with self.lock:
            aid=api.get("id")
            if aid in self.usage:
                self.usage[aid]=max(0,int(self.usage.get(aid,0))-1)

    def update_one_balance(self,api,remain):
        """更新单个 Key 余额，然后重新汇总。
        多 API 并发时不能只改界面文字，必须写回数据库再 refresh_from_db。
        """
        try:
            if not api:
                return
            remain=int(remain)
            threshold=获取余额停用阈值()
            enabled=1 if remain>=threshold else 0
            status="正常" if remain>=threshold else f"余额低于{threshold}，已停用"
            API数据库.update_balance(api["id"],remain,enabled,status,auto_disable_low=True)
            self.refresh_from_db()
            if remain<threshold:
                try:
                    打印输出(f"API【{api.get('name','未命名')}】余额 {remain} RH币，低于停用阈值 {threshold}，已自动改为否，后续不再参与并发分配")
                except:
                    pass
        except Exception as e:
            try:
                打印输出(f"更新API余额失败：{e}")
            except:
                pass

    def refresh_one_balance(self,api):
        """实时查询当前任务使用的 API Key 真实余额。"""
        try:
            if not api or not api.get("api_key"):
                return None
            remain=int(json.loads(余额查询(api.get("api_key","")).run())["data"]["remainCoins"])
            self.update_one_balance(api,remain)
            return remain
        except Exception as e:
            try:
                打印输出(f"刷新单个API余额失败：{api.get('name','未命名')} {e}")
            except:
                pass
            return None
API管理器=API运行管理器()
def 读取配置(key, default=""):
    try:
        ok, value = 配置数据库.查询字段(key, "field1")
        if ok and value is not None:
            return str(value)
    except:
        pass
    return str(default)
def 保存配置(key, value):
    try:
        配置数据库.保存或更新(str(key), str(value) if value is not None else "")
    except:
        pass

class 余额查看(QThread):
    text_printed=pyqtSignal(str)
yuercakang=余额查看()
def 余额查看KIMI(KIMI密钥输入框):
    """兼容旧函数名：检查火山方舟 Doubao 视觉 API Key 是否可用。

    方舟对话接口使用 Bearer API Key 鉴权；这里不再查询 KIMI 余额，
    而是向 Doubao-Seed-1.6-vision 发送一个极小文本请求做可用性检测。
    UI 仍复用原来的余额标签：1 表示连接可用，0- 表示不可用。
    """
    global yuercakang
    try:
        api_key=str(KIMI密钥输入框 or "").strip()
        if not api_key:
            yuercakang.text_printed.emit("0-")
            return
        client=OpenAI(api_key=api_key,base_url=ARK_BASE_URL)
        client.chat.completions.create(
            model=ARK_VISION_MODEL,
            messages=[{"role":"user","content":"ping"}],
            max_tokens=1,
        )
        yuercakang.text_printed.emit("1")
    except Exception:
        yuercakang.text_printed.emit("0-")

def 获取余额停用阈值():
    """API余额低于该值时自动停用；默认100，可在API Key管理中心修改。"""
    try:
        v=int(float(读取配置("api_balance_disable_threshold", "100") or 100))
        return max(0, v)
    except:
        return 100

def 保存余额停用阈值(value):
    try:
        保存配置("api_balance_disable_threshold", max(0, int(value or 0)))
    except:
        保存配置("api_balance_disable_threshold", 100)
class PrintSignal(QObject):
    text_printed=pyqtSignal(str)
    batch_received=pyqtSignal(list)
    task_started=pyqtSignal(str,str)
    task_finished=pyqtSignal(str,str,str)
    task_status=pyqtSignal(str,str)
    task_api_assigned=pyqtSignal(str,str)
    bulk_clear_done=pyqtSignal(list)
    retry_row_update=pyqtSignal(str,str)
    bulk_retry_done=pyqtSignal(int)
    progress_updated=pyqtSignal(float)
    balance_updated=pyqtSignal(object)
    decode_copy_done=pyqtSignal(bool,str)
    textgen_progress_updated=pyqtSignal(float)
    textgen_stats_updated=pyqtSignal(int,int,int,int,int)
    textgen_running_changed=pyqtSignal(bool)
    textgen_file_loaded=pyqtSignal(object,str)
    img2img_progress_updated=pyqtSignal(float)
    img2img_stats_updated=pyqtSignal(int,int,int,int,int)
    img2img_running_changed=pyqtSignal(bool)
    img2img_result_saved=pyqtSignal(str,str)
    img2img_import_batch=pyqtSignal(object)
    img2img_import_finished=pyqtSignal(object)
    cutout_progress_updated=pyqtSignal(float)
    cutout_stats_updated=pyqtSignal(int,int,int,int,int)
    cutout_running_changed=pyqtSignal(bool)
    cutout_result_saved=pyqtSignal(str,str)
    cutout_import_batch=pyqtSignal(object)
    cutout_import_finished=pyqtSignal(object)
print_signal=PrintSignal()
class yingcangl(QThread):
    text_printed=pyqtSignal()
yingcang=yingcangl()
class xianshidl(QThread):
    text_printed=pyqtSignal()
xianshid=xianshidl()
class 打印输出:
    def __init__(self,SPU=None,店铺=None,内容=None):
        with 锁:
            t=time.strftime("%Y年%m月%d日 %H:%M:%S",time.localtime(time.time()))
            print_signal.text_printed.emit(f"{t}  {SPU}")
class UltraSmoothProgressBar(QProgressBar):
    def __init__(self,*args,**kwargs):
        super().__init__(*args,**kwargs)
        self._real_value=0.0
        self._display_value=0.0
        self.animation=QVariantAnimation()
        self.animation.setEasingCurve(QEasingCurve.OutCubic)
        self.animation.valueChanged.connect(self._handle_animation_update)
        self.render_timer=QTimer()
        self.render_timer.setTimerType(Qt.PreciseTimer)
        self.render_timer.timeout.connect(self._smooth_render)
        self.render_timer.start(16)
        self.setMinimumHeight(24)
        self.setTextVisible(False)
    def _handle_animation_update(self,value):
        self._real_value=float(value)
    def _smooth_render(self):
        self._display_value+=(self._real_value-self._display_value)*0.1
        self.repaint()
    def paintEvent(self,event):
        painter=QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        bg_rect=QRectF(0,0,self.width(),self.height())
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor("#1E1E1E"))
        painter.drawRoundedRect(bg_rect,10,10)
        border_rect=QRectF(1,1,self.width()-2,self.height()-2)
        painter.setPen(QColor("#3A3A3A"))
        painter.setBrush(Qt.NoBrush)
        painter.drawRoundedRect(border_rect,8,8)
        progress_width=(self._display_value/100)*(self.width()-4)
        gradient=QLinearGradient(0,0,progress_width,0)
        gradient.setColorAt(0,QColor("#FF7F50"))
        gradient.setColorAt(0.5,QColor("#FF4500"))
        gradient.setColorAt(1,QColor("#FF0000"))
        progress_rect=QRectF(2,2,progress_width,self.height()-4)
        painter.setPen(Qt.NoPen)
        painter.setBrush(gradient)
        painter.drawRoundedRect(progress_rect,8,8)
        painter.setPen(QColor("white"))
        painter.setFont(self.font())
        painter.drawText(bg_rect,Qt.AlignCenter,f"{self._display_value:.1f}%")
    def setValueSmoothly(self,target,duration=1200):
        self.animation.stop()
        self.animation.setDuration(duration)
        self.animation.setStartValue(float(self._real_value))
        self.animation.setEndValue(float(target))
        self.animation.start()
class 余额查询:
    def __init__(self, api_key=None):
        global API_KEY
        self.apiKey=(api_key if api_key is not None else API_KEY).strip()

    def run(self):
        if not self.apiKey:
            return "出错"
        try:
            conn=http.client.HTTPSConnection("www.runninghub.cn")
            payload=json.dumps({"apikey":self.apiKey})
            conn.request("POST","/uc/openapi/accountStatus",payload,{'Host':'www.runninghub.cn','Content-Type':'application/json'})
            res=conn.getresponse()
            body=res.read().decode("utf-8")
            print(body)
            return body
        except:
            return "出错"
class ImageReceiver:
    def __init__(self):
        self.app=Flask(__name__)
        # 原图预下载必须与 API 可用总并发解耦于表格分页。
        # 旧版固定只有 5 个下载槽，页面显示 50 条时队列通常刚下载一两张就被 AI 调度取走，
        # 会造成分配批次长期偏小；页面显示 1000 条时主界面渲染较慢，下载队列偶尔积压，
        # 才会表现为能够一次分配满。现在按照 API 总并发自动准备下载槽和预下载工作线程。
        API管理器.refresh_from_db()
        self.预下载线程锁=threading.RLock()
        self.预下载线程数=0
        self.下载并发上限=max(5,min(40,int(API管理器.get_total_concurrency() or 5)))
        self.下载限制=threading.Semaphore(self.下载并发上限)
        self.堵塞数据=[]
        self.历史图片网址=[]
        self.q=queue.Queue()
        global API_KEY
        self.apiKey=""
        self.headers={"User-Agent":"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/115 Safari/537.36"}
        self.文件名重复=[]
        self.显示=threading.Lock()
        self.lock=threading.Lock()
        self.queue_lock=threading.Lock()
        self.total_tasks=0
        self.finished_tasks=0
        self.取消任务=set()
        self.产品ID数据库=产品ID数据库
        self.队列序号锁=threading.Lock()
        self.下一个分配序号=0
        self.下一个AI入队序号=0
        self.预下载完成缓存={}
        # 预下载使用可增量扩容的固定线程池：线程数量跟随 API 总并发，
        # 但最多 40，既能持续喂满 AI 槽位，也不会按每张图片无限创建线程。
        self.预下载队列=queue.Queue()
        self.启动预下载线程池(self.下载并发上限)
        if API管理器.get_enabled_count()<=0:
            打印输出("暂无可用API Key：请点击主界面的 API Key配置 添加并刷新余额")
        else:
            打印输出(f"已加载可用API Key：{API管理器.get_enabled_count()} 个，总并发：{API管理器.get_total_concurrency()}")
        # 队列线程必须始终启动，否则界面会一直停在“等待下载原图”。
        threading.Thread(target=self.AI生图,daemon=True).start()
        self.setup_route()
        self.run()


    def _保存完成产品ID(self, product_id):
        product_id=str(product_id or "").strip()
        if not product_id:
            return
        with self.queue_lock:
            if self.产品ID数据库.是否存在(product_id):
                return
            self.产品ID数据库.保存或更新(product_id)
            try:
                打印输出(f"已保存产品ID到本地：{product_id}")
            except Exception as e:
                打印输出(f"保存产品ID失败：{product_id} {e}")

    def _整理商品信息(self, raw):
        raw=raw or {}
        url=str(raw.get("url","")).strip()
        product_id=str(raw.get("productId", raw.get("product_id","")) or "").strip()
        title=str(raw.get("title","") or "").strip()
        price=str(raw.get("price","") or "").strip()
        sales=raw.get("sales","")
        try:
            if isinstance(sales,str):
                sales=sales.replace(",","").strip()
                sales=int(float(sales)) if sales else 0
            else:
                sales=int(sales or 0)
        except:
            sales=0
        # 兼容油猴脚本不同字段名：
        # 旧版可能发 isHot / hot，新版发 hotSale。
        # 之前这里只接收 isHot/hot，所以 hotSale=True 到后台会显示“否”。
        is_hot=raw.get("isHot", raw.get("hotSale", raw.get("hot", False)))
        if isinstance(is_hot,str):
            is_hot=is_hot.strip().lower() in ("1","true","yes","y","是","热销","热销款","hot","hotsale","hot_sale")
        else:
            is_hot=bool(is_hot)
        return {
            "url":url,
            "productId":product_id,
            "title":title,
            "price":price,
            "sales":sales,
            "isHot":is_hot
        }

    def _生成唯一文件名(self):
        with self.lock:
            while True:
                n=int(time.time()*1000)
                if n not in self.文件名重复:
                    self.文件名重复.append(n)
                    return n
                time.sleep(0.001)

    def _更新进度(self):
        if self.total_tasks<=0:
            print_signal.progress_updated.emit(0)
        else:
            print_signal.progress_updated.emit(min(100,(self.finished_tasks/self.total_tasks)*100))

    def 删除等待任务(self,url):
        """删除还没开始AI提取的任务：
        - 已经下载完、正在等待AI队列的：直接从队列移除
        - 正在预下载原图的：加入取消集合，下载完成后不会进入AI队列
        """
        removed=False
        with self.queue_lock:
            self.取消任务.add(url)
            nq=queue.Queue()
            while not self.q.empty():
                try:
                    item=self.q.get_nowait()
                    item_url=item.get("url", item) if isinstance(item,dict) else item
                    if item_url==url:
                        removed=True
                        try:
                            local_file=item.get("file","") if isinstance(item,dict) else ""
                            if local_file and os.path.exists(local_file): os.remove(local_file)
                        except: pass
                        continue
                    nq.put(item)
                except:
                    break
            self.q=nq
            if url in self.历史图片网址:
                self.历史图片网址.remove(url)
                removed=True
            if removed:
                self.total_tasks=max(0,self.total_tasks-1)
        if removed:
            打印输出(f"已删除未提取任务：{url}")
            self._更新进度()
        return removed

    def 清空等待任务(self):
        """清空还没进入AI处理的任务。已在AI提取中的任务不强制中断。
        已优化：同时清理“等待预下载”和“等待AI提取”的队列，并建议从后台线程调用，避免主界面卡顿。
        """
        arr=[]
        seen=set()
        with self.queue_lock:
            # 1）清空等待AI提取队列
            nq=queue.Queue()
            while not self.q.empty():
                try:
                    item=self.q.get_nowait()
                    u=item.get("url", item) if isinstance(item,dict) else item
                    if u and u not in seen:
                        arr.append(u); seen.add(u)
                    self.取消任务.add(u)
                    try:
                        local_file=item.get("file","") if isinstance(item,dict) else ""
                        if local_file and os.path.exists(local_file): os.remove(local_file)
                    except: pass
                    if u in self.历史图片网址:
                        self.历史图片网址.remove(u)
                except:
                    break
            self.q=nq

            # 2）清空等待预下载队列，避免点了清空后后面又继续下载
            try:
                ndq=queue.Queue()
                while not self.预下载队列.empty():
                    try:
                        item=self.预下载队列.get_nowait()
                        u=item.get("url", item) if isinstance(item,dict) else item
                        if u and u not in seen:
                            arr.append(u); seen.add(u)
                        self.取消任务.add(u)
                        if u in self.历史图片网址:
                            self.历史图片网址.remove(u)
                        try:
                            self.预下载队列.task_done()
                        except:
                            pass
                    except:
                        break
                self.预下载队列=ndq
            except:
                pass

            self.total_tasks=max(0,self.total_tasks-len(arr))
        if arr:
            打印输出(f"已清空未提取任务：{len(arr)} 个")
            self._更新进度()
        return arr

    def 下载图片(self,data):
        with self.下载限制:
            for _ in range(5):
                try:
                    os.makedirs(os.path.join(os.getcwd(),"图片下载"),exist_ok=True)
                    r=requests.get(data,headers=self.headers,timeout=50)
                    r.raise_for_status()
                    name=self._生成唯一文件名()
                    save_file=os.path.join(os.getcwd(),"图片下载",f"{name}.jpg")
                    with open(save_file,'wb') as f:
                        for chunk in r.iter_content(262144): f.write(chunk)
                    with Image.open(save_file) as img:
                        if img.mode in ('RGBA','LA','P'): img=img.convert('RGB')
                        img.save(save_file,"JPEG",quality=100,optimize=True)
                    打印输出(f"成功下载：{data}")
                    break
                except Exception as e:
                    打印输出(e)

    def 获取最新APIKey(self):
        global API_KEY
        self.apiKey=(API_KEY or "").strip()
        return self.apiKey

    def 获取提取对象名称(self):
        global 提取对象名称
        txt=str(提取对象名称).strip()
        return txt if txt else "Product"

    def 分配队列序号(self):
        with self.队列序号锁:
            seq=self.下一个分配序号
            self.下一个分配序号+=1
            return seq

    def 按队列顺序加入AI队列(self,qitem):
        """表格继续按接收顺序显示，但AI队列不再等待前面图片下载完成。
        下载完成的任务立即进入待提取队列，避免总并发12却只有1个任务在跑。
        """
        url=qitem.get("url","")
        with self.queue_lock:
            if url in self.取消任务:
                try:
                    f=qitem.get("file","")
                    if f and os.path.exists(f):
                        os.remove(f)
                except:
                    pass
                print_signal.task_status.emit(url,"已取消")
                return
            self.q.put(qitem)
        print_signal.task_status.emit(url,"等待提取")
        打印输出(f"已进入AI待提取队列：当前等待 {self.q.qsize()} 个")

    def 预下载原图(self,item_info):
        """收到任务后立刻下载原图，下载成功后才加入AI待提取队列。"""
        info=self._整理商品信息(item_info if isinstance(item_info,dict) else {"url":item_info})
        url=info.get("url","")
        product_id=info.get("productId","")
        原图路径=""
        try:
            if not url:
                return
            if product_id and self.产品ID数据库.是否存在(product_id):
                print_signal.task_status.emit(url,"已提取过，跳过")
                打印输出(f"跳过已提取产品ID：{product_id}")
                return
            with self.queue_lock:
                if url in self.取消任务:
                    return
            print_signal.task_status.emit(url,"下载原图中")
            for retry_i in range(5):
                try:
                    with self.queue_lock:
                        if url in self.取消任务:
                            print_signal.task_status.emit(url,"已取消")
                            return
                    print_signal.task_status.emit(url,f"下载原图中 {retry_i+1}/5")
                    os.makedirs(os.path.join(os.getcwd(),"AI图片下载"),exist_ok=True)
                    with self.下载限制:
                        with requests.get(url,headers=self.headers,stream=True,timeout=(10,60),verify=False) as r:
                            r.raise_for_status()
                            name=self._生成唯一文件名()
                            原图路径=os.path.join(os.getcwd(),"AI图片下载",f"{name}.jpg")
                            written=0
                            with open(原图路径,'wb') as f:
                                for chunk in r.iter_content(262144):
                                    if chunk:
                                        f.write(chunk)
                                        written+=len(chunk)
                    if written<=0:
                        raise Exception("下载到的原图为空")
                    with Image.open(原图路径) as img:
                        if img.mode in ('RGBA','LA','P'): img=img.convert('RGB')
                        img.save(原图路径,"JPEG",quality=100,optimize=True)
                    print_signal.task_started.emit(url,原图路径)
                    打印输出(f"原图预下载完成，已加入待提取：{url}")
                    with self.queue_lock:
                        if url in self.取消任务:
                            try:
                                if os.path.exists(原图路径): os.remove(原图路径)
                            except: pass
                            print_signal.task_status.emit(url,"已取消")
                            return
                        qitem=dict(info)
                        qitem["file"]=原图路径
                    self.按队列顺序加入AI队列(qitem)
                    return
                except Exception as e:
                    打印输出(f"原图下载失败，准备重试 {retry_i+1}/5：{url}  {e}")
                    time.sleep(0.5)
            print_signal.task_finished.emit(url,"","原图下载失败")
            with self.queue_lock:
                if url in self.历史图片网址:
                    try: self.历史图片网址.remove(url)
                    except: pass
            self.finished_tasks+=1
            self._更新进度()
        except Exception as e:
            print_signal.task_finished.emit(url,"",f"下载异常：{e}")
            self.finished_tasks+=1
            self._更新进度()

    def 生图(self,item,api_info=None):
        图片ID=[]
        emitted=False
        if isinstance(item,dict):
            url=item.get("url","")
            原图路径=item.get("file","")
            info=item.get("info",{})
            product_id=str(item.get("productId","") or "").strip()
        else:
            url=str(item)
            原图路径=""
            info={}
            product_id=""
        try:
            if api_info is None:
                api_info=api_info or API管理器.acquire_api(timeout=5)
            if not api_info or not api_info.get("api_key"):
                print_signal.task_finished.emit(url,"","无可用API Key")
                emitted=True
                打印输出("任务停止：无可用API Key，请在API Key配置中添加并刷新余额")
                return

            api_name=api_info.get("name","未命名")
            api_id=api_info.get("id","")
            api_tail=(api_info.get("api_key","")[-6:] if api_info.get("api_key","") else "空")
            打印输出(f"已分配API：{api_name}  ID：{api_id}  Key尾号：{api_tail}  当前运行：{API管理器.get_running_count()} / 总并发：{API管理器.get_total_concurrency()}")
            print_signal.task_api_assigned.emit(url, api_name)
            if not 原图路径 or not os.path.exists(原图路径):
                print_signal.task_finished.emit(url,"","原图文件不存在")
                emitted=True
                return

            print_signal.task_status.emit(url,"上传接口中")
            for _ in range(5):
                try:
                    with open(原图路径,'rb') as f:
                        files=[('file',(原图路径,f,'image/png'))]
                        res=requests.post("https://www.runninghub.cn/task/openapi/upload",headers={'Host':'www.runninghub.cn'},data={"apiKey":api_info.get("api_key","")},files=files,timeout=60)
                    图片ID.append([res.json()["data"]["fileName"],res.json()["data"]["fileType"]])
                    break
                except Exception as e:
                    打印输出(f"上传失败：API【{api_name}】ID【{api_id}】Key尾号【{api_tail}】 文件：{原图路径} 错误：{e}")
            else:
                打印输出(f"上传最终失败：API【{api_name}】ID【{api_id}】Key尾号【{api_tail}】 URL：{url}")
                print_signal.task_finished.emit(url,"","上传失败"); emitted=True; return

            for imgid in 图片ID:
                try:
                    print_signal.task_status.emit(url,"AI提取中")
                    res=requests.post("https://www.runninghub.cn/task/openapi/ai-app/run",headers={'Content-Type':'application/json'},json={
                        "webappId":"1954146641597087746",
                        "apiKey":api_info.get("api_key",""),
                        "nodeInfoList":[
                            {"nodeId":"189","fieldName":"image","fieldValue":imgid[0],"description":"上传原图"},
                            {"nodeId":"235","fieldName":"text","fieldValue":f"Extract patterns from the {self.获取提取对象名称()} in the image and present them as clean, complete vector-style illustrations. The illustrations stand alone, are visually balanced, and have naturally processed edges. Remove wrinkles from the surface of the patterns.","description":"提示词"}
                        ]},timeout=30)
                    if res.status_code==200 and res.json().get("msg")=="success":
                        task_id=res.json()["data"]["taskId"]
                        for wait_i in range(1,300):
                            if wait_i % 5 == 0 or wait_i >= 295:
                                print_signal.task_status.emit(url,f"等待结果 {wait_i}/300")
                            conn=http.client.HTTPSConnection("www.runninghub.cn")
                            conn.request("POST","/task/openapi/outputs",json.dumps({"apiKey":api_info.get("api_key",""),"taskId":task_id}),{'Content-Type':'application/json'})
                            result=json.loads(conn.getresponse().read().decode("utf-8"))
                            conn.close()
                            time.sleep(1)
                            if result.get("msg")=="success":
                                rr=requests.get(result["data"][0]["fileUrl"],stream=True,timeout=30)
                                rr.raise_for_status()
                                save_path=os.path.join(os.getcwd(),"提取印花完成")
                                os.makedirs(save_path,exist_ok=True)
                                out=os.path.join(save_path,f"{int(time.time()*1000)}.jpg")
                                with open(out,'wb') as f:
                                    for chunk in rr.iter_content(1024): f.write(chunk)
                                remain=API管理器.refresh_one_balance(api_info)
                                if remain is None:
                                    remain="未知"
                                打印输出(f"✅ 图片已保存到: {out}  API：【{api_info.get('name','未命名')}】 余额：【{remain}】 RH币")
                                print_signal.balance_updated.emit(remain)
                                self._保存完成产品ID(product_id)
                                self.保存已提取产品ID(info,out)
                                print_signal.task_finished.emit(url,out,"提取完成")
                                emitted=True
                                break
                        if not emitted:
                            打印输出(f"图片提取失败：API【{api_name}】ID【{api_id}】Key尾号【{api_tail}】 URL：{url}")
                            print_signal.task_finished.emit(url,"","提取失败"); emitted=True
                    else:
                        打印输出(f"图片提取失败：API【{api_name}】ID【{api_id}】Key尾号【{api_tail}】 返回：{res.text}")
                        print_signal.task_finished.emit(url,"","提取失败"); emitted=True
                except Exception as e:
                    打印输出(f"任务失败：API【{api_name}】ID【{api_id}】Key尾号【{api_tail}】 URL：{url} 错误：{e}")
                    print_signal.task_finished.emit(url,"","任务失败"); emitted=True
        except Exception as e:
            打印输出(f"任务异常：API【{api_info.get('name','未命名') if api_info else '无'}】ID【{api_info.get('id','') if api_info else ''}】 URL：{url} 错误：{e}")
            print_signal.task_finished.emit(url,"",f"异常：{e}"); emitted=True
        finally:
            if not emitted:
                print_signal.task_finished.emit(url,"","未知结束")
            try:
                API管理器.release_api(api_info)
            except:
                pass
            try: self.堵塞数据.remove(item)
            except: pass
            self.finished_tasks+=1
            self._更新进度()

    def AI生图(self):
        打印输出("成功启用AI印花提取功能")
        last_slot_log=0
        last_pool_sync=0
        while True:
            try:
                # API Key 的并发配置可能在程序运行中修改，每秒同步一次预下载能力。
                # 这里只扩容不强行缩容，避免正在下载时减少信号量导致死锁。
                if time.time()-last_pool_sync>=1:
                    self.同步预下载并发()
                    last_pool_sync=time.time()
                total_con=API管理器.get_total_concurrency()
                if total_con<=0:
                    if time.time()-last_slot_log>5:
                        打印输出("AI队列等待中：暂无可用API Key，请检查API配置/余额/启用状态")
                        last_slot_log=time.time()
                    time.sleep(0.5)
                    continue

                if self.q.empty():
                    time.sleep(0.12)
                    continue

                waiting=self.q.qsize()
                running=API管理器.get_running_count()
                free=max(0,total_con-running)
                if free<=0:
                    time.sleep(0.08)
                    continue

                apis=API管理器.acquire_batch(min(waiting,free))
                if not apis:
                    time.sleep(0.08)
                    continue

                # 控制台显示本批分配情况
                batch_count={}
                for api in apis:
                    name=api.get("name","未命名")
                    batch_count[name]=batch_count.get(name,0)+1
                batch_text="，".join([f"{name}:{count}张" for name,count in batch_count.items()])
                打印输出(f"本批AI分配：{batch_text}；等待={waiting}，运行={API管理器.get_running_count()}/{total_con}")

                for api_info in apis:
                    with self.queue_lock:
                        if self.q.empty():
                            API管理器.release_api(api_info)
                            break
                        item=self.q.get()
                    self.堵塞数据.append(item)
                    item_url=item.get("url", item) if isinstance(item,dict) else item
                    print_signal.task_status.emit(item_url,f"提取中：{api_info.get('name','API')}")
                    threading.Thread(target=self.生图,args=(item,api_info),daemon=True).start()
                    self.q.task_done()

                time.sleep(0.03)
            except Exception as e:
                打印输出(f"AI队列异常：{e}")
                time.sleep(0.5)

    def 获取建议预下载并发(self):
        """根据当前可用 API 槽位计算原图预下载并发，与表格每页显示数量完全无关。"""
        try:
            total=max(1,int(API管理器.get_total_concurrency() or 1))
        except:
            total=1
        return max(5,min(40,total))

    def 同步预下载并发(self):
        """API 总并发提高时同步增加下载许可和工作线程。
        已启动线程不强制减少，避免任务运行中缩容造成信号量等待或队列断流。
        """
        target=self.获取建议预下载并发()
        try:
            with self.预下载线程锁:
                current=max(1,int(getattr(self,"下载并发上限",1) or 1))
                if target>current:
                    for _ in range(target-current):
                        self.下载限制.release()
                    self.下载并发上限=target
            self.启动预下载线程池(target)
        except Exception as e:
            打印输出(f"同步原图预下载并发失败：{e}")
        return max(target,int(getattr(self,"下载并发上限",target) or target))

    def 启动预下载线程池(self,target_count=None):
        """按目标数量增量启动后台预下载线程，不重复创建已有线程。"""
        try:
            target=int(target_count if target_count is not None else self.获取建议预下载并发())
        except:
            target=5
        target=max(1,min(40,target))
        with self.预下载线程锁:
            while self.预下载线程数<target:
                self.预下载线程数+=1
                index=self.预下载线程数
                threading.Thread(
                    target=self.预下载工作线程,
                    name=f"预下载线程-{index}",
                    daemon=True
                ).start()

    def 加入预下载队列(self, info):
        try:
            # 接收新任务时立即同步一次，确保新增或调高的 API 并发可以立刻获得足够原图。
            self.同步预下载并发()
            self.预下载队列.put(info)
            try:
                u=info.get("url","") if isinstance(info,dict) else str(info)
                if u:
                    print_signal.task_status.emit(u,"等待下载原图")
            except:
                pass
        except Exception as e:
            打印输出(f"加入预下载队列失败：{e}")

    def 预下载工作线程(self):
        while True:
            try:
                info=self.预下载队列.get()
                try:
                    self.预下载原图(info)
                finally:
                    self.预下载队列.task_done()
            except Exception as e:
                打印输出(f"预下载线程异常：{e}")
                time.sleep(0.3)

    def _延迟入队(self, urls):
        # 兼容旧调用：现在接收任务后会先预下载原图，下载成功后才入AI队列。
        for u in urls:
            self.加入预下载队列(u)


    def 产品ID是否已提取(self, product_id):
        product_id=str(product_id or "").strip()
        if not product_id:
            return False
        return bool(self.产品ID数据库.是否存在(product_id))

    def 保存已提取产品ID(self, info, output_path=""):
        try:
            product_id=str(info.get("productId","") or info.get("product_id","") or "").strip()
            if not product_id:
                return
            title=str(info.get("title","") or "")
            sales=str(info.get("sales","") or "")
            is_hot=str(info.get("isHot", info.get("hotSale", info.get("hot",""))) or "")
            price=str(info.get("price","") or "")
            self.产品ID数据库.保存或更新(product_id, title, sales, is_hot, price, output_path)
            打印输出(f"产品ID已保存到本地数据库：{product_id}")
        except Exception as e:
            打印输出(f"保存产品ID失败：{e}")


    def 重新加入失败任务(self, info, origin_path=""):
        """把失败任务重新加入队列。优先复用已下载原图，避免重复下载。"""
        try:
            info=self._整理商品信息(info if isinstance(info,dict) else {"url":info})
            url=info.get("url","")
            product_id=info.get("productId","")
            if not url:
                return False, "URL为空"
            if product_id and self.产品ID数据库.是否存在(product_id):
                打印输出(f"跳过已完成产品ID：{product_id}")
                return False, "产品ID已完成"
            with self.queue_lock:
                try: self.取消任务.discard(url)
                except: pass
                if url not in self.历史图片网址:
                    self.历史图片网址.append(url)
                self.total_tasks+=1
            info["_queueSeq"]=self.分配队列序号()
            if origin_path and os.path.exists(origin_path):
                qitem=dict(info); qitem["file"]=origin_path
                self.按队列顺序加入AI队列(qitem)
                打印输出(f"失败任务已重新加入AI队列：{url}")
            else:
                print_signal.task_status.emit(url,"等待下载原图")
                self.加入预下载队列(info)
                打印输出(f"失败任务已重新预下载并加入队列：{url}")
            self._更新进度()
            return True, "已重新加入队列"
        except Exception as e:
            打印输出(f"重新加入失败任务异常：{e}")
            return False, str(e)

    def setup_route(self):
        @self.app.route('/api/images',methods=['POST'])
        def receive():
            try:
                data=request.json
                if data["Task"]=="Download":
                    for i in data["images"]:
                        threading.Thread(target=self.下载图片,args=(i["url"],),daemon=True).start()
                elif data["Task"]=="Printing extraction":
                    new_items=[]
                    skipped=0
                    duplicated=0
                    with self.queue_lock:
                        for raw in data.get("images",[]):
                            info=self._整理商品信息(raw)
                            u=info.get("url","")
                            pid=info.get("productId","")
                            if not u:
                                continue
                            if pid and self.产品ID数据库.是否存在(pid):
                                skipped+=1
                                打印输出(f"已提取过，跳过产品ID：{pid}")
                                continue
                            if u in self.历史图片网址:
                                duplicated+=1
                                continue
                            self.历史图片网址.append(u)
                            info["_queueSeq"]=self.分配队列序号()
                            new_items.append(info)
                        self.total_tasks+=len(new_items)
                    if new_items:
                        print_signal.batch_received.emit(new_items)
                        self._更新进度()
                        打印输出(f"已接收印花提取任务：{len(new_items)} 个，开始预下载原图；已跳过完成产品ID：{skipped} 个，重复URL：{duplicated} 个")
                        for info in list(new_items):
                            self.加入预下载队列(info)
                    else:
                        打印输出(f"未新增任务：已跳过完成产品ID：{skipped} 个，重复URL：{duplicated} 个")
                return jsonify({"status":"数据已接收"}),200
            except Exception as e:
                打印输出(f"出错:{e}")
                return jsonify({"error":str(e)}),400

    def run(self):
        threading.Thread(target=lambda:run_simple('localhost',4999,self.app),daemon=True).start()
class NoWheelComboBox(QComboBox):
    """禁用鼠标滚轮切换，避免表头筛选误操作。"""
    def wheelEvent(self,event):
        event.ignore()

class FolderDropLineEdit(QLineEdit):
    """只接收文件夹拖入的路径输入框。"""
    folderDropped=pyqtSignal(str)

    def __init__(self,*args,**kwargs):
        super().__init__(*args,**kwargs)
        self.setAcceptDrops(True)

    def _folder_from_mime(self,mime_data):
        try:
            if mime_data.hasUrls():
                for url in mime_data.urls():
                    local_path=str(url.toLocalFile() or "").strip()
                    if local_path:
                        path=os.path.abspath(local_path)
                        if os.path.isdir(path):
                            return path
            if mime_data.hasText():
                path=str(mime_data.text() or "").strip().strip('"')
                if path.lower().startswith("file://"):
                    path=QUrl(path).toLocalFile()
                path=os.path.abspath(os.path.expanduser(path)) if path else ""
                if path and os.path.isdir(path):
                    return path
        except:
            pass
        return ""

    def dragEnterEvent(self,event):
        if self._folder_from_mime(event.mimeData()):
            event.acceptProposedAction()
        else:
            event.ignore()

    def dragMoveEvent(self,event):
        if self._folder_from_mime(event.mimeData()):
            event.acceptProposedAction()
        else:
            event.ignore()

    def dropEvent(self,event):
        folder=self._folder_from_mime(event.mimeData())
        if not folder:
            event.ignore()
            return
        self.setText(folder)
        self.folderDropped.emit(folder)
        event.acceptProposedAction()

class ExcelDropLineEdit(QLineEdit):
    """支持把单个 .xlsx 文件拖入的路径输入框。"""
    fileDropped=pyqtSignal(str)

    def __init__(self,*args,**kwargs):
        super().__init__(*args,**kwargs)
        self.setAcceptDrops(True)

    def _xlsx_from_mime(self,mime_data):
        try:
            if mime_data.hasUrls():
                for url in mime_data.urls():
                    local_path=str(url.toLocalFile() or "").strip()
                    if local_path:
                        path=os.path.abspath(local_path)
                        if os.path.isfile(path) and path.lower().endswith(".xlsx"):
                            return path
            if mime_data.hasText():
                path=str(mime_data.text() or "").strip().strip('"')
                if path.lower().startswith("file://"):
                    path=QUrl(path).toLocalFile()
                path=os.path.abspath(os.path.expanduser(path)) if path else ""
                if path and os.path.isfile(path) and path.lower().endswith(".xlsx"):
                    return path
        except:
            pass
        return ""

    def dragEnterEvent(self,event):
        if self._xlsx_from_mime(event.mimeData()):
            event.acceptProposedAction()
        else:
            event.ignore()

    def dragMoveEvent(self,event):
        if self._xlsx_from_mime(event.mimeData()):
            event.acceptProposedAction()
        else:
            event.ignore()

    def dropEvent(self,event):
        path=self._xlsx_from_mime(event.mimeData())
        if not path:
            event.ignore()
            return
        self.setText(path)
        self.fileDropped.emit(path)
        event.acceptProposedAction()

class PaginationWidget(QWidget):
    pageChanged=pyqtSignal(int)
    pageSizeChanged=pyqtSignal(int)

    def __init__(self,total_items=0,page_size=100,current_page=1,parent=None):
        super().__init__(parent)
        self.total_items=total_items
        self.page_size=page_size
        self.current_page=current_page
        self.total_pages=max(1,(self.total_items+self.page_size-1)//self.page_size)
        self.initUI()
        self.updatePages()

    def initUI(self):
        layout=QHBoxLayout(self)
        layout.setContentsMargins(8,6,8,6)
        layout.setSpacing(8)

        self.label_total=QLabel("共有 0 条")
        self.label_total.setObjectName("PaginationTotal")
        layout.addWidget(self.label_total)

        self.page_size_box=NoWheelComboBox()
        self.page_size_box.setObjectName("PageSizeCombo")
        self.page_size_box.addItems(["50 条/页","100 条/页","200 条/页","500 条/页","1000 条/页"])
        self.page_size_box.setCurrentText(f"{self.page_size} 条/页" if f"{self.page_size} 条/页" in [self.page_size_box.itemText(i) for i in range(self.page_size_box.count())] else "100 条/页")
        self.page_size_box.currentTextChanged.connect(self._on_page_size_changed)
        layout.addWidget(self.page_size_box)

        self.btn_prev=QPushButton("<")
        self.btn_prev.setObjectName("PageNavBtn")
        self.btn_prev.setFixedSize(34,34)
        self.btn_prev.clicked.connect(self.onPrevPage)
        layout.addWidget(self.btn_prev)

        self.pages_layout=QHBoxLayout()
        self.pages_layout.setSpacing(5)
        layout.addLayout(self.pages_layout)

        self.btn_next=QPushButton(">")
        self.btn_next.setObjectName("PageNavBtn")
        self.btn_next.setFixedSize(34,34)
        self.btn_next.clicked.connect(self.onNextPage)
        layout.addWidget(self.btn_next)

        layout.addWidget(QLabel("跳到"))
        self.jump_input=QLineEdit()
        self.jump_input.setObjectName("PageJumpInput")
        self.jump_validator=QIntValidator(1,999999,self)
        self.jump_input.setValidator(self.jump_validator)
        self.jump_input.setAlignment(Qt.AlignCenter)
        self.jump_input.setFixedSize(58,32)
        self.jump_input.setPlaceholderText("页码")
        self.jump_input.returnPressed.connect(self.jumpToInputPage)
        layout.addWidget(self.jump_input)
        self.btn_jump=QPushButton("跳转")
        self.btn_jump.setObjectName("PageNavBtn")
        self.btn_jump.setFixedHeight(34)
        self.btn_jump.clicked.connect(self.jumpToInputPage)
        layout.addWidget(self.btn_jump)

        layout.addStretch(1)

        self.status_label=QLabel("第 1 / 1 页")
        self.status_label.setObjectName("PaginationStatus")
        layout.addWidget(self.status_label)

    def _on_page_size_changed(self,text):
        try:
            size=int(str(text).split()[0])
            if size!=self.page_size:
                self.page_size=size
                self.current_page=1
                self._recalc()
                self.updatePages()
                self.pageSizeChanged.emit(size)
        except:
            pass

    def _recalc(self):
        self.total_pages=max(1,(self.total_items+self.page_size-1)//self.page_size)
        if self.current_page>self.total_pages:
            self.current_page=self.total_pages
        if self.current_page<1:
            self.current_page=1

    def onPrevPage(self):
        if self.current_page>1:
            self.current_page-=1
            self.updatePages()
            self.pageChanged.emit(self.current_page)

    def onNextPage(self):
        if self.current_page<self.total_pages:
            self.current_page+=1
            self.updatePages()
            self.pageChanged.emit(self.current_page)

    def onPageClicked(self,page):
        if isinstance(page,int) and page!=self.current_page:
            self.current_page=page
            self.updatePages()
            self.pageChanged.emit(page)

    def jumpToInputPage(self):
        try:
            page=int(str(self.jump_input.text() or "").strip())
        except:
            return
        page=max(1,min(page,self.total_pages))
        if page!=self.current_page:
            self.current_page=page
            self.updatePages()
            self.pageChanged.emit(page)
        else:
            self.updatePages()

    def updatePages(self):
        self._recalc()
        self.label_total.setText(f"共有 {self.total_items} 条")
        self.status_label.setText(f"第 {self.current_page} / {self.total_pages} 页")
        self.jump_validator.setRange(1,max(1,self.total_pages))
        if not self.jump_input.hasFocus():
            self.jump_input.setText(str(self.current_page))

        for i in reversed(range(self.pages_layout.count())):
            item=self.pages_layout.itemAt(i)
            w=item.widget()
            if w:
                w.deleteLater()

        self.btn_prev.setEnabled(self.current_page>1)
        self.btn_next.setEnabled(self.current_page<self.total_pages)

        pages=[]
        if self.total_pages<=7:
            pages=list(range(1,self.total_pages+1))
        elif self.current_page<=4:
            pages=[1,2,3,4,5,"...",self.total_pages]
        elif self.current_page>=self.total_pages-3:
            pages=[1,"...",self.total_pages-4,self.total_pages-3,self.total_pages-2,self.total_pages-1,self.total_pages]
        else:
            pages=[1,"...",self.current_page-1,self.current_page,self.current_page+1,"...",self.total_pages]

        for page in pages:
            btn=QPushButton(str(page))
            if page=="...":
                btn.setObjectName("PageEllipsis")
                btn.setEnabled(False)
            else:
                btn.setObjectName("PageCurrent" if page==self.current_page else "PageBtn")
                btn.clicked.connect(lambda checked=False,p=page:self.onPageClicked(p))
            btn.setFixedHeight(32)
            btn.setMinimumWidth(32)
            self.pages_layout.addWidget(btn)

    def setTotalItems(self,total_items):
        new_total=max(0,int(total_items or 0))
        # 数量没有变化时不要反复删除并重建分页按钮。
        # 50 条/页通常页数更多，旧逻辑在频繁状态刷新时会产生大量 deleteLater 事件，
        # 占用主线程并加重“分页影响任务运行”的表象。
        if new_total==self.total_items:
            self._recalc()
            return
        self.total_items=new_total
        self._recalc()
        self.updatePages()

    def setCurrentPage(self,page):
        page=max(1,min(int(page),self.total_pages))
        if page!=self.current_page:
            self.current_page=page
            self.updatePages()
            self.pageChanged.emit(self.current_page)

    def getCurrentPage(self):
        return self.current_page

    def getPageSize(self):
        return self.page_size
class APIKeyConfigDialog(QDialog):
    def __init__(self,parent=None):
        super().__init__(parent)
        self.setWindowTitle("API Key 管理中心")
        self.resize(900,560)
        self.setObjectName("ApiDialog")
        self.setStyleSheet("""
            QDialog#ApiDialog{background:#EEF2F7;color:#0F172A;font-family:"Microsoft YaHei UI","Segoe UI";font-size:13px;}
            QFrame#ApiCard{background:#FFFFFF;border:1px solid #E2E8F0;border-radius:18px;}
            QLabel#ApiTitle{font-size:20px;font-weight:900;color:#0F172A;}
            QLabel#ApiStat{background:#F8FAFC;border:1px solid #E2E8F0;border-radius:10px;padding:8px 12px;color:#334155;font-weight:900;}
            QPushButton{background:#111827;color:white;border:none;border-radius:10px;padding:8px 14px;font-weight:800;}
            QPushButton:hover{background:#0F766E;}
            QTableWidget{background:#FFFFFF;border:none;gridline-color:#E2E8F0;selection-background-color:#DBEAFE;selection-color:#0F172A;border-radius:12px;}
            QHeaderView::section{background:#F1F5F9;color:#334155;padding:9px;border:none;border-right:1px solid #E2E8F0;font-weight:900;}
            QTableWidget::item{padding:8px;}
        """)
        root=QVBoxLayout(self)
        root.setContentsMargins(14,14,14,14)
        root.setSpacing(12)

        card=QFrame()
        card.setObjectName("ApiCard")
        lay=QVBoxLayout(card)
        lay.setContentsMargins(14,14,14,14)
        lay.setSpacing(10)

        top=QHBoxLayout()
        title=QLabel("API Key 管理中心")
        title.setObjectName("ApiTitle")
        self.stat=QLabel("总Key：0 | 可用：0 | 总余额：0 RH币 | 总并发：0")
        self.stat.setObjectName("ApiStat")
        top.addWidget(title)
        top.addStretch(1)
        top.addWidget(self.stat)
        lay.addLayout(top)

        btns=QHBoxLayout()
        self.add_btn=QPushButton("添加API Key")
        self.goto_site_btn=QPushButton("前往该网站")
        self.refresh_btn=QPushButton("刷新余额")
        self.filter_btn=QPushButton(f"筛选余额<{获取余额停用阈值()}")
        self.close_btn=QPushButton("关闭")
        self.add_btn.clicked.connect(self.add_api)
        self.goto_site_btn.clicked.connect(self.open_runninghub_site)
        self.refresh_btn.clicked.connect(self.refresh_balance)
        self.filter_btn.clicked.connect(self.filter_low_balance)
        self.close_btn.clicked.connect(self.accept)
        btns.addWidget(self.add_btn)
        btns.addWidget(self.goto_site_btn)
        btns.addWidget(QLabel("|"))
        btns.addWidget(self.refresh_btn)
        btns.addWidget(self.filter_btn)
        btns.addStretch(1)
        btns.addWidget(self.close_btn)
        lay.addLayout(btns)

        threshold_row=QHBoxLayout()
        threshold_label=QLabel("余额低于")
        threshold_label.setStyleSheet("font-weight:900;color:#334155;")
        self.threshold_spin=QSpinBox()
        self.threshold_spin.setRange(0,999999999)
        self.threshold_spin.setValue(获取余额停用阈值())
        self.threshold_spin.setSuffix(" RH币 自动停用")
        self.threshold_spin.setFixedWidth(190)
        self.threshold_spin.setStyleSheet("QSpinBox{background:#F8FAFC;border:1px solid #CBD5E1;border-radius:10px;padding:7px 10px;font-weight:900;color:#0F172A;} QSpinBox::up-button,QSpinBox::down-button{width:0;border:none;}")
        self.threshold_spin.valueChanged.connect(self.on_threshold_changed)
        threshold_tip=QLabel("生成完成后会自动查询当前API Key余额，低于该值就把是否启用改为否，并停止后续分配。")
        threshold_tip.setStyleSheet("color:#64748B;font-weight:700;")
        threshold_row.addWidget(threshold_label)
        threshold_row.addWidget(self.threshold_spin)
        threshold_row.addWidget(threshold_tip)
        threshold_row.addStretch(1)
        lay.addLayout(threshold_row)

        self.table=QTableWidget(0,5,self)
        self.table.setHorizontalHeaderLabels(["名称","API Key","并发","是否启用","余额"])
        self.table.horizontalHeader().setSectionResizeMode(0,QHeaderView.Fixed)
        self.table.horizontalHeader().setSectionResizeMode(1,QHeaderView.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(2,QHeaderView.Fixed)
        self.table.horizontalHeader().setSectionResizeMode(3,QHeaderView.Fixed)
        self.table.horizontalHeader().setSectionResizeMode(4,QHeaderView.Fixed)
        self.table.setColumnWidth(0,140)
        self.table.setColumnWidth(2,80)
        self.table.setColumnWidth(3,100)
        self.table.setColumnWidth(4,120)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setContextMenuPolicy(Qt.CustomContextMenu)
        self.table.customContextMenuRequested.connect(self.show_menu)
        lay.addWidget(self.table)

        root.addWidget(card)
        self.load_table()

    def on_threshold_changed(self,value):
        保存余额停用阈值(value)
        # 阈值变化后立刻重算可用状态，低于新阈值的Key会显示为否并退出并发分配。
        for api in API数据库.all():
            remain=int(api.get("remain",0) or 0)
            enabled=1 if remain>=获取余额停用阈值() and int(api.get("user_enabled",1))==1 else 0
            status="正常" if enabled else ("手动停用" if int(api.get("user_enabled",1))!=1 else "余额不足")
            API数据库.update_balance(api["id"],remain,enabled,status,auto_disable_low=False)
        API管理器.refresh_from_db()
        self.load_table()
        if self.parent():
            self.parent().update_api_summary()

    def open_runninghub_site(self):
        try:
            QDesktopServices.openUrl(QUrl("https://www.runninghub.cn/"))
        except Exception as e:
            QMessageBox.warning(self,"打开失败",f"无法打开网站：{e}")

    def mask_key(self,k):
        return str(k or "")

    def load_table(self):
        self.apis=API数据库.all()
        self.table.setRowCount(0)
        total_balance=sum(int(a.get("remain",0) or 0) for a in self.apis)
        enabled=sum(1 for a in self.apis if int(a.get("enabled",0))==1 and int(a.get("user_enabled",1))==1 and int(a.get("remain",0))>=获取余额停用阈值())
        total_con=sum(int(a.get("concurrent_num",1) or 1) for a in self.apis if int(a.get("enabled",0))==1 and int(a.get("user_enabled",1))==1 and int(a.get("remain",0))>=获取余额停用阈值())
        self.stat.setText(f"总Key：{len(self.apis)} | 可用：{enabled} | 总余额：{total_balance} RH币 | 总并发：{total_con} | 停用阈值：{获取余额停用阈值()} RH币")
        try:
            self.filter_btn.setText(f"筛选余额<{获取余额停用阈值()}")
        except:
            pass
        for a in self.apis:
            row=self.table.rowCount()
            self.table.insertRow(row)
            self.table.setRowHeight(row,42)
            self.table.setItem(row,0,QTableWidgetItem(str(a.get("name",""))))
            self.table.setItem(row,1,QTableWidgetItem(self.mask_key(a.get("api_key",""))))
            self.table.setItem(row,2,QTableWidgetItem(str(a.get("concurrent_num",1))))

            chk=QCheckBox("启用")
            chk.setStyleSheet("QCheckBox{font-weight:800;color:#334155;} QCheckBox::indicator{width:18px;height:18px;}")
            chk.blockSignals(True)
            chk.setChecked(int(a.get("user_enabled",1))==1 and int(a.get("remain",0))>=获取余额停用阈值())
            if int(a.get("remain",0))<获取余额停用阈值():
                chk.setChecked(False)
                chk.setEnabled(False)
                chk.setText("否")
            else:
                chk.setText("是" if chk.isChecked() else "否")
            chk.blockSignals(False)
            chk.stateChanged.connect(lambda state, api_id=a["id"], widget=chk: self.toggle_enabled(api_id,state,widget))
            self.table.setCellWidget(row,3,chk)

            remain_item=QTableWidgetItem(f'{int(a.get("remain",0) or 0)} RH币')
            if int(a.get("remain",0) or 0)<获取余额停用阈值():
                remain_item.setForeground(QBrush(QColor("#DC2626")))
            else:
                remain_item.setForeground(QBrush(QColor("#16A34A")))
            self.table.setItem(row,4,remain_item)

    def toggle_enabled(self,api_id,state,widget):
        api=None
        for a in API数据库.all():
            if int(a.get("id"))==int(api_id):
                api=a
                break
        if api and int(api.get("remain",0))<获取余额停用阈值():
            widget.blockSignals(True)
            widget.setChecked(False)
            widget.setText("否")
            widget.setEnabled(False)
            widget.blockSignals(False)
            return
        user_enabled=1 if state==Qt.Checked else 0
        API数据库.set_user_enabled(api_id,user_enabled)
        widget.setText("是" if user_enabled else "否")
        API管理器.refresh_from_db()
        self.load_table()
        if self.parent():
            self.parent().update_api_summary()

    def current_api(self,row=None):
        if row is None:
            row=self.table.currentRow()
        if row<0 or row>=len(self.apis):
            return None
        return self.apis[row]

    def add_api(self):
        name,ok=QInputDialog.getText(self,"添加API Key","名称：")
        if not ok or not str(name).strip():
            return
        key,ok=QInputDialog.getText(self,"添加API Key","API Key：")
        if not ok or not str(key).strip():
            return
        con,ok=QInputDialog.getInt(self,"添加API Key","并发数：",1,1,20,1)
        if not ok:
            return
        API数据库.save(None,str(name).strip(),str(key).strip(),con,0,0,"未检测",1)
        API管理器.refresh_from_db()
        self.load_table()
        # 新增后自动刷新余额，不需要手动点
        for a in API数据库.all():
            if a.get("api_key")==str(key).strip():
                self.refresh_single(a)
                break
        if self.parent():
            self.parent().update_api_summary()

    def refresh_balance(self):
        self.refresh_btn.setEnabled(False)
        self.refresh_btn.setText("刷新中...")
        self._refresh_done=False
        def worker():
            API管理器.refresh_balances()
            self._refresh_done=True
            try:
                print_signal.balance_updated.emit(API管理器.get_total_balance())
            except:
                pass
        threading.Thread(target=worker,daemon=True).start()
        self._check_refresh_timer=QTimer(self)
        self._check_refresh_timer.timeout.connect(self._check_refresh_done)
        self._check_refresh_timer.start(300)

    def _check_refresh_done(self):
        if getattr(self,"_refresh_done",False):
            try:
                self._check_refresh_timer.stop()
            except:
                pass
            self.after_refresh()

    def after_refresh(self):
        self.refresh_btn.setEnabled(True)
        self.refresh_btn.setText("刷新余额")
        self.load_table()
        if self.parent():
            self.parent().update_api_summary()

    def filter_low_balance(self):
        # 余额低于当前阈值固定显示“否”，无法启用；这里刷新表格即可
        self.load_table()
        QMessageBox.information(self,"筛选完成","余额低于当前阈值的API Key已固定为否，不会加入AI提取。")

    def show_menu(self,pos):
        row=self.table.rowAt(pos.y())
        if row<0:
            return
        api=self.current_api(row)
        if not api:
            return
        menu=QMenu(self)
        refresh_act=menu.addAction("刷新余额")
        copy_act=menu.addAction("复制API Key")
        edit_act=menu.addAction("编辑名称/并发")
        del_act=menu.addAction("删除")
        res=menu.exec_(self.table.viewport().mapToGlobal(pos))
        if res==refresh_act:
            self.refresh_single(api)
        elif res==copy_act:
            QApplication.clipboard().setText(api.get("api_key",""))
        elif res==edit_act:
            self.edit_api(api)
        elif res==del_act:
            API数据库.delete(api["id"])
            self.load_table()
            API管理器.refresh_from_db()
            if self.parent():
                self.parent().update_api_summary()

    def refresh_single(self,api):
        key=api.get("api_key","")
        remain=0
        enabled=0
        status="查询失败"
        try:
            remain=int(json.loads(余额查询(key).run())["data"]["remainCoins"])
            enabled=1 if remain>=获取余额停用阈值() else 0
            status="正常" if remain>=获取余额停用阈值() else "余额不足"
        except:
            pass
        API数据库.update_balance(api["id"],remain,enabled,status)
        self.load_table()
        API管理器.refresh_from_db()
        if self.parent():
            self.parent().update_api_summary()

    def closeEvent(self,event):
        try:
            API管理器.refresh_from_db()
            if self.parent():
                self.parent().update_api_summary()
        except:
            pass
        super().closeEvent(event)

    def edit_api(self,api):
        name,ok=QInputDialog.getText(self,"编辑API","名称：",text=api.get("name",""))
        if not ok:
            return
        con,ok=QInputDialog.getInt(self,"编辑API","并发数：",int(api.get("concurrent_num",1) or 1),1,20,1)
        if not ok:
            return
        API数据库.save(api["id"],str(name).strip(),api.get("api_key",""),con,api.get("enabled",0),api.get("remain",0),api.get("status",""),api.get("user_enabled",1))
        self.load_table()
        API管理器.refresh_from_db()
        if self.parent():
            self.parent().update_api_summary()
class ImagePreview(QLabel):
    def __init__(self):
        super().__init__(None,Qt.ToolTip)
        self.setWindowFlags(Qt.ToolTip|Qt.FramelessWindowHint)
        self.setStyleSheet("background:#0B1220;border:2px solid #38BDF8;border-radius:12px;padding:8px;")
        self.setAlignment(Qt.AlignCenter)
        self.resize(360,360)
        self.setAttribute(Qt.WA_TransparentForMouseEvents,True)
        self.setAttribute(Qt.WA_ShowWithoutActivating,True)
        # 记录当前是谁打开了大图预览，避免印花提取表格的检测定时器
        # 错误关闭图生图缩略图刚打开的预览窗口。
        self.preview_owner=None

    def _load_preview_pixmap(self,path):
        """优先使用 QPixmap；不支持的图片格式再由 Pillow 转为内存 PNG。"""
        pix=QPixmap(path)
        if not pix.isNull():
            return pix
        try:
            with Image.open(path) as image:
                image.seek(0)
                if image.mode not in ("RGB","RGBA"):
                    image=image.convert("RGBA")
                memory=io.BytesIO()
                image.save(memory,format="PNG")
                pix.loadFromData(memory.getvalue(),"PNG")
        except Exception:
            return QPixmap()
        return pix

    def show_image(self,path,pos,owner=None):
        if not path or not os.path.exists(path):
            self.hide_for_owner(owner,force=True)
            return
        pix=self._load_preview_pixmap(path)
        if pix.isNull():
            self.hide_for_owner(owner,force=True)
            return
        self.preview_owner=owner
        self.setPixmap(pix.scaled(340,340,Qt.KeepAspectRatio,Qt.SmoothTransformation))
        target=pos+QPoint(18,18)
        try:
            screen=QApplication.screenAt(pos) or QApplication.primaryScreen()
            geo=screen.availableGeometry()
            x=min(max(target.x(),geo.left()+8),geo.right()-self.width()-8)
            y=min(max(target.y(),geo.top()+8),geo.bottom()-self.height()-8)
            target=QPoint(x,y)
        except Exception:
            pass
        self.move(target)
        self.show()
        self.raise_()

    def hide_for_owner(self,owner=None,force=False):
        """只允许当前预览的拥有者关闭窗口，避免不同表格互相抢占。"""
        try:
            if force or self.preview_owner is owner:
                self.preview_owner=None
                self.hide()
        except Exception:
            pass

class HoverImageLabel(QLabel):
    """图生图表格缩略图；使用稳定悬停逻辑显示共用大图预览窗口。"""
    def __init__(self,path,preview_window,parent=None,size=72,tooltip_text=""):
        super().__init__(parent)
        self.image_path=str(path or "")
        self.preview_window=preview_window
        self.preview_size=max(36,int(size or 72))
        self.setFixedSize(self.preview_size,self.preview_size)
        self.setAlignment(Qt.AlignCenter)
        self.setMouseTracking(True)
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip(tooltip_text or self.image_path)
        self.setStyleSheet(
            "QLabel{background:#F8FAFC;border:1px solid #CBD5E1;"
            "border-radius:8px;padding:2px;}"
            "QLabel:hover{background:#FFFFFF;border:2px solid #38BDF8;}"
        )
        # 鼠标从一个缩略图快速移到另一个缩略图时，不立即关闭预览，
        # 避免界面闪烁或刚显示就消失。
        self._hide_preview_timer=QTimer(self)
        self._hide_preview_timer.setSingleShot(True)
        self._hide_preview_timer.setInterval(140)
        self._hide_preview_timer.timeout.connect(self._hide_preview_if_needed)

    def _show_hover_preview(self):
        try:
            self._hide_preview_timer.stop()
            if self.image_path and os.path.isfile(self.image_path):
                pos=self.mapToGlobal(QPoint(self.width(),self.height()))
                self.preview_window.show_image(self.image_path,pos,owner=self)
        except Exception:
            pass

    def _hide_preview_if_needed(self):
        try:
            local_pos=self.mapFromGlobal(QCursor.pos())
            if not self.rect().contains(local_pos):
                self.preview_window.hide_for_owner(self)
        except Exception:
            pass

    def enterEvent(self,event):
        self._show_hover_preview()
        super().enterEvent(event)

    def mouseMoveEvent(self,event):
        # 鼠标在缩略图内部移动时持续保持预览，不重复关闭或闪烁。
        try:
            self._hide_preview_timer.stop()
            if (not self.preview_window.isVisible()) or self.preview_window.preview_owner is not self:
                self._show_hover_preview()
        except Exception:
            pass
        super().mouseMoveEvent(event)

    def leaveEvent(self,event):
        try:
            self._hide_preview_timer.start()
        except Exception:
            pass
        super().leaveEvent(event)

    def hideEvent(self,event):
        try:
            self._hide_preview_timer.stop()
            self.preview_window.hide_for_owner(self)
        except Exception:
            pass
        super().hideEvent(event)
class FloatingMiniIcon(QWidget):
    """右侧贴边悬浮接收图标；关闭窗口后显示，右键可退出。"""
    def __init__(self, main_window):
        super().__init__(None)
        self.main_window=main_window
        self.dragging=False
        self.was_dragged=False
        self.drag_offset=QPoint(0,0)
        self.drag_start_global=QPoint(0,0)
        self._expand_progress=0.0
        self.is_expanded=False
        self.base_w=62
        self.base_h=62
        self.expanded_w=152
        self.expanded_h=240
        self.hover_timer=QTimer(self)
        self.hover_timer.timeout.connect(self.update)
        self.hover_timer.setInterval(500)
        self.anim=QPropertyAnimation(self,b"expandProgress",self)
        self.anim.setEasingCurve(QEasingCurve.OutCubic)
        self.anim.setDuration(230)
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.Tool | Qt.WindowStaysOnTopHint)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setMouseTracking(True)
        self.resize(self.base_w,self.base_h)
        self.hide()

    def getExpandProgress(self):
        return self._expand_progress

    def setExpandProgress(self,value):
        self._expand_progress=float(value)
        w=int(self.base_w+(self.expanded_w-self.base_w)*self._expand_progress)
        h=int(self.base_h+(self.expanded_h-self.base_h)*self._expand_progress)
        right=self.geometry().right()
        top=self.y()
        self.resize(w,h)
        self.move(right-w+1,top)
        self.update()

    expandProgress=pyqtProperty(float,getExpandProgress,setExpandProgress)

    def _screen_geo(self):
        screen=QApplication.screenAt(QCursor.pos()) or QApplication.primaryScreen()
        return screen.availableGeometry()

    def stick_to_right(self):
        geo=self._screen_geo()
        self.move(geo.right()-self.width()-8, min(max(self.y(),geo.top()+20),geo.bottom()-self.height()-20))

    def show_at_right(self):
        geo=self._screen_geo()
        self.resize(self.base_w,self.base_h)
        self._expand_progress=0.0
        if self.x()<geo.left() or self.x()>geo.right() or self.y()<geo.top() or self.y()>geo.bottom():
            self.move(geo.right()-self.width()-8, geo.center().y()-self.height()//2)
        self.stick_to_right()
        self.show()
        self.raise_()

    def start_expand(self):
        if self.is_expanded:
            return
        self.is_expanded=True
        self.anim.stop()
        self.anim.setStartValue(self._expand_progress)
        self.anim.setEndValue(1.0)
        self.anim.start()
        self.hover_timer.start()

    def start_collapse(self):
        self.is_expanded=False
        self.hover_timer.stop()
        self.anim.stop()
        self.anim.setStartValue(self._expand_progress)
        self.anim.setEndValue(0.0)
        self.anim.start()

    def enterEvent(self,event):
        self.start_expand()

    def leaveEvent(self,event):
        self.start_collapse()

    def contextMenuEvent(self,event):
        menu=QMenu(self)
        show_act=menu.addAction("显示界面")
        exit_act=menu.addAction("退出软件")
        res=menu.exec_(event.globalPos())
        if res==show_act:
            self.restore_main()
        elif res==exit_act:
            self.exit_app()

    def mousePressEvent(self,event):
        if event.button()==Qt.LeftButton:
            self.dragging=True
            self.was_dragged=False
            self.drag_start_global=event.globalPos()
            self.drag_offset=event.globalPos()-self.frameGeometry().topLeft()
            event.accept()

    def mouseMoveEvent(self,event):
        if self.dragging:
            if (event.globalPos()-self.drag_start_global).manhattanLength()>4:
                self.was_dragged=True
            geo=self._screen_geo()
            p=event.globalPos()-self.drag_offset
            self.move(min(max(p.x(),geo.left()+4),geo.right()-self.width()-4),
                      min(max(p.y(),geo.top()+4),geo.bottom()-self.height()-4))
            event.accept()

    def mouseReleaseEvent(self,event):
        if event.button()==Qt.LeftButton:
            was_dragged=self.was_dragged
            self.dragging=False
            self.stick_to_right()
            event.accept()
            if not was_dragged:
                self.restore_main()

    def restore_main(self):
        self.start_collapse()
        self.hide()
        self.main_window.restore_from_floating_icon()

    def exit_app(self):
        try:
            self.hide()
            self.close()
            self.main_window.real_exit()
        except:
            os._exit(0)

    def _counts(self):
        try:
            return self.main_window.get_generation_counts()
        except:
            return (0,0,0,0)

    def _balance(self):
        try:
            return int(API管理器.get_total_balance() or 0)
        except:
            return 0

    def _local_download_count(self):
        try:
            return int(self.main_window.get_local_download_count() or 0)
        except:
            return 0

    def paintEvent(self,event):
        painter=QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        p=self._expand_progress

        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor(15,23,42,65))
        painter.drawRoundedRect(QRectF(7,8,self.width()-10,self.height()-10),18,18)

        rect=QRectF(5,5,self.width()-10,self.height()-10)
        grad=QLinearGradient(0,0,self.width(),self.height())
        grad.setColorAt(0,QColor("#0EA5E9"))
        grad.setColorAt(0.55,QColor("#2563EB"))
        grad.setColorAt(1,QColor("#4F46E5"))
        painter.setBrush(grad)
        painter.setPen(QColor("#DBEAFE"))
        painter.drawRoundedRect(rect,18,18)

        # 接收/收件箱图标
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor(255,255,255,245))
        painter.drawRoundedRect(QRectF(17,34,28,13),4,4)
        painter.setPen(QColor(255,255,255,245))
        painter.setBrush(Qt.NoBrush)
        painter.drawLine(19,34,25,27)
        painter.drawLine(43,34,35,27)
        painter.drawLine(25,27,35,27)
        painter.setPen(QColor("#DBEAFE"))
        painter.drawLine(31,15,31,27)
        painter.setBrush(QColor("#DBEAFE"))
        painter.drawPolygon(QPoint(25,23),QPoint(37,23),QPoint(31,31))
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor("#22C55E"))
        painter.drawEllipse(QRectF(40,14,9,9))

        balance=self._balance()
        # 收起状态也显示总余额，方便不用打开主界面就能看余额。
        small_font=painter.font()
        small_font.setFamily("Microsoft YaHei UI")
        small_font.setPointSize(6)
        small_font.setBold(True)
        painter.setFont(small_font)
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor(15,23,42,120))
        painter.drawRoundedRect(QRectF(9,50,44,11),5,5)
        painter.setPen(QColor("#DCFCE7"))
        painter.drawText(QRectF(10,49,42,12),Qt.AlignCenter,f"余{balance}")

        if p>0.08:
            wait,doing,done,failed=self._counts()
            local_count=self._local_download_count()
            font=painter.font()
            font.setFamily("Microsoft YaHei UI")
            font.setPointSize(9)
            font.setBold(True)
            painter.setFont(font)
            rows=[("余额",balance,QColor("#DCFCE7")),("本地下载",local_count,QColor("#DDD6FE")),("等待",wait,QColor("#FDE68A")),("提取中",doing,QColor("#BFDBFE")),("完成",done,QColor("#BBF7D0")),("失败",failed,QColor("#FECACA"))]
            y0=65
            for i,(name,num,color) in enumerate(rows):
                row_p=max(0,min(1,(p-(0.16+i*0.11))/0.35))
                if row_p<=0:
                    continue
                y=y0+i*23
                x=18+i*5
                painter.setPen(Qt.NoPen)
                painter.setBrush(QColor(15,23,42,int(80*row_p)))
                painter.drawRoundedRect(QRectF(x,y,112-i*5,20),8,8)
                c=QColor(color); c.setAlpha(int(255*row_p))
                painter.setPen(c)
                painter.drawText(QRectF(x+8,y,100,20),Qt.AlignVCenter|Qt.AlignLeft,f"{name}：{num}")

            hint_alpha=int(180*max(0,min(1,(p-0.72)/0.28)))
            if hint_alpha>0:
                small=painter.font()
                small.setPointSize(7)
                small.setBold(False)
                painter.setFont(small)
                painter.setPen(QColor(219,234,254,hint_alpha))
                painter.drawText(QRectF(12,self.height()-24,self.width()-24,18),Qt.AlignCenter,"右键退出 · 点击显示")
class 文生图管理器:
    """读取 Excel 后，复用现有 API运行管理器 的 Key、余额和并发槽位执行文生图。"""
    接口地址="https://www.runninghub.cn/openapi/v2/run/ai-app/2001189051854094338"

    def __init__(self):
        self.lock=threading.RLock()
        self.任务队列=queue.Queue()
        self.停止事件=threading.Event()
        self.运行中=False
        self.总任务=0
        self.完成任务=0
        self.成功任务=0
        self.失败任务=0
        self.保存图片数=0
        self.活动任务=0
        self._完成提示已输出=False
    def 启动(self,任务列表):
        with self.lock:
            if self.运行中:
                return False,"文生图正在运行"
            API管理器.refresh_from_db()
            if API管理器.get_enabled_count()<=0:
                return False,"没有可用的 API Key，请先在 API Key配置 中添加、启用并刷新余额"
            self.任务队列=queue.Queue()
            for task in list(任务列表 or []):
                self.任务队列.put(dict(task))
            self.停止事件.clear()
            self.运行中=True
            self.总任务=self.任务队列.qsize()
            self.完成任务=0
            self.成功任务=0
            self.失败任务=0
            self.保存图片数=0
            self.活动任务=0
            self._完成提示已输出=False
        self._发送状态()
        print_signal.textgen_running_changed.emit(True)
        打印输出(f"文生图已开始：共 {self.总任务} 条 Excel 任务，可用Key {API管理器.get_enabled_count()} 个，共享总并发 {API管理器.get_total_concurrency()}")
        threading.Thread(target=self._调度循环,name="文生图调度线程",daemon=True).start()
        return True,"已开始"

    def 停止(self):
        with self.lock:
            if not self.运行中:
                return False,"文生图当前没有运行"
            self.停止事件.set()
            移除数量=0
            while True:
                try:
                    self.任务队列.get_nowait()
                    self.任务队列.task_done()
                    移除数量+=1
                except queue.Empty:
                    break
                except:
                    break
            # 停止后进度只统计已经开始或已经完成的任务，正在请求的任务会正常收尾。
            self.总任务=max(self.完成任务+self.活动任务,0)
        打印输出(f"已停止继续分配文生图任务，已取消等待任务 {移除数量} 条；正在运行的 {self.活动任务} 条会正常完成")
        self._发送状态()
        self._检查是否结束()
        return True,"已停止继续分配"

    def 是否运行中(self):
        with self.lock:
            return bool(self.运行中)

    def _发送状态(self):
        with self.lock:
            total=int(self.总任务)
            done=int(self.完成任务)
            success=int(self.成功任务)
            failed=int(self.失败任务)
            saved=int(self.保存图片数)
        progress=0.0 if total<=0 else min(100.0,(done/total)*100.0)
        print_signal.textgen_progress_updated.emit(progress)
        print_signal.textgen_stats_updated.emit(total,done,success,failed,saved)

    def _调度循环(self):
        最后等待日志=0.0
        while True:
            try:
                with self.lock:
                    running=self.运行中
                    active=self.活动任务
                    stopped=self.停止事件.is_set()
                if not running:
                    return
                if stopped:
                    if active<=0:
                        self._结束运行()
                        return
                    time.sleep(0.1)
                    continue

                waiting=self.任务队列.qsize()
                if waiting<=0:
                    if active<=0:
                        self._结束运行()
                        return
                    time.sleep(0.08)
                    continue

                total_con=API管理器.get_total_concurrency()
                running_count=API管理器.get_running_count()
                free=max(0,total_con-running_count)
                if total_con<=0 or free<=0:
                    if total_con<=0 and time.time()-最后等待日志>5:
                        打印输出("文生图队列等待中：暂无可用 API Key 或余额不足")
                        最后等待日志=time.time()
                    time.sleep(0.12)
                    continue

                apis=API管理器.acquire_batch(min(waiting,free))
                if not apis:
                    time.sleep(0.08)
                    continue

                for api_info in apis:
                    if self.停止事件.is_set():
                        API管理器.release_api(api_info)
                        continue
                    try:
                        task=self.任务队列.get_nowait()
                    except queue.Empty:
                        API管理器.release_api(api_info)
                        break
                    with self.lock:
                        self.活动任务+=1
                    threading.Thread(
                        target=self._执行任务,
                        args=(task,api_info),
                        name=f"文生图-{task.get('excel_row','')}",
                        daemon=True
                    ).start()
                time.sleep(0.02)
            except Exception as e:
                打印输出(f"文生图调度异常：{e}")
                time.sleep(0.3)

    def _执行任务(self,task,api_info):
        成功=False
        保存数量=0
        row=task.get("excel_row","")
        api_name=api_info.get("name","未命名")
        api_id=api_info.get("id","")
        api_tail=(api_info.get("api_key","")[-6:] if api_info.get("api_key","") else "空")
        try:
            打印输出(
                f"文生图第 {row} 行已分配 API：【{api_name}】 ID：【{api_id}】 Key尾号：【{api_tail}】 "
                f"尺寸：{task.get('width')}×{task.get('height')} 数量：{task.get('batch_size')}"
            )
            payload={
                "nodeInfoList":[
                    {
                        "nodeId":"7",
                        "fieldName":"height",
                        "fieldValue":str(task.get("height")),
                        "description":"图片高度"
                    },
                    {
                        "nodeId":"7",
                        "fieldName":"width",
                        "fieldValue":str(task.get("width")),
                        "description":"图片宽度"
                    },
                    {
                        "nodeId":"7",
                        "fieldName":"batch_size",
                        "fieldValue":str(task.get("batch_size")),
                        "description":"图片数量"
                    },
                    {
                        "nodeId":"17",
                        "fieldName":"value",
                        "fieldValue":str(task.get("prompt","") or ""),
                        "description":"提示语"
                    },
                    {
                        "nodeId":"16",
                        "fieldName":"value",
                        "fieldValue":str(task.get("style","") or ""),
                        "description":"风格描述"
                    }
                ],
                "instanceType":"default",
                "usePersonalQueue":"false"
            }
            headers={
                "Content-Type":"application/json",
                "Authorization":f"Bearer {api_info.get('api_key','')}"
            }
            最后错误=""
            for attempt in range(1,4):
                try:
                    打印输出(f"文生图第 {row} 行正在请求，尝试 {attempt}/3")
                    response=requests.post(self.接口地址,headers=headers,json=payload,timeout=(20,900))
                    if response.status_code == 200 and response.json().get("status") == "RUNNING" and response.json().get("taskId"):
                        taskId=response.json().get("taskId")
                        for i in range(100):
                            conn = http.client.HTTPSConnection("www.runninghub.cn")
                            conn.request("POST", "/task/openapi/outputs",
                                         json.dumps({"apiKey": api_info.get("api_key", ""), "taskId": taskId}),
                                         {'Content-Type': 'application/json'})
                            result = json.loads(conn.getresponse().read().decode("utf-8"))
                            conn.close()
                            if result.get("msg") == "success":
                                保存数量=self._保存结果图片(result.get("data"),row)
                                if 保存数量 <= 0:
                                    raise Exception("结果图片下载失败")
                                成功 = True
                                break
                            else:
                                time.sleep(1)
                        else:
                            raise Exception("结果图片下载失败")
                        成功 = True
                        break
                    else:
                        time.sleep(1)
                except Exception as e:
                    最后错误=str(e)
                    打印输出(f"文生图第 {row} 行第 {attempt}/3 次失败：{e}")
                    if attempt<3:
                        time.sleep(min(5,attempt*1.5))
            if 成功:
                remain=API管理器.refresh_one_balance(api_info)
                print_signal.balance_updated.emit(remain if remain is not None else API管理器.get_total_balance())
                打印输出(f"✅ 文生图第 {row} 行完成，已保存 {保存数量} 张到【文生图完成】；API：【{api_name}】余额：【{remain if remain is not None else '未知'}】RH币")
            else:
                remain = API管理器.refresh_one_balance(api_info)
                print_signal.balance_updated.emit(remain if remain is not None else API管理器.get_total_balance())
                打印输出(f"❌ 文生图第 {row} 行失败：{最后错误}")
        except Exception as e:
            remain = API管理器.refresh_one_balance(api_info)
            print_signal.balance_updated.emit(remain if remain is not None else API管理器.get_total_balance())
            打印输出(f"❌ 文生图第 {row} 行异常：{e}")
        finally:
            try:
                API管理器.release_api(api_info)
            except:
                pass
            try:
                self.任务队列.task_done()
            except:
                pass
            with self.lock:
                self.活动任务=max(0,self.活动任务-1)
                self.完成任务+=1
                if 成功:
                    self.成功任务+=1
                    self.保存图片数+=int(保存数量)
                else:
                    self.失败任务+=1
            self._发送状态()
            self._检查是否结束()

    def _保存结果图片(self,results,excel_row):
        folder=os.path.join(os.getcwd(),"文生图完成")
        os.makedirs(folder,exist_ok=True)
        saved=0
        for index,result in enumerate(list(results or []),1):
            url=str((result or {}).get("fileUrl","") or "").strip()
            if not url:
                continue
            output_type=str((result or {}).get("fileType","") or "").strip().lower()
            if not re.fullmatch(r"[a-z0-9]{2,5}",output_type):
                m=re.search(r"\.([A-Za-z0-9]{2,5})(?:\?|$)",url)
                output_type=m.group(1).lower() if m else "png"
            filename=f"第{excel_row}行_{time.time_ns()}_{index}.{output_type}"
            path=os.path.join(folder,filename)
            with requests.get(
                    url,
                    stream=True,
                    timeout=(15, 180),
                    verify=False,
                    proxies={"http": None, "https": None}  # 禁用 HTTP 和 HTTPS 代理
            ) as rr:
                rr.raise_for_status()
                with open(path, "wb") as f:
                    for chunk in rr.iter_content(262144):
                        if chunk:
                            f.write(chunk)
            if os.path.exists(path) and os.path.getsize(path)>0:
                saved+=1
        return saved

    def _检查是否结束(self):
        with self.lock:
            should_end=self.运行中 and self.活动任务<=0 and (self.停止事件.is_set() or self.任务队列.empty())
        if should_end:
            self._结束运行()

    def _结束运行(self):
        with self.lock:
            if not self.运行中:
                return
            self.运行中=False
            stopped=self.停止事件.is_set()
            total=self.总任务
            done=self.完成任务
            success=self.成功任务
            failed=self.失败任务
            saved=self.保存图片数
            self.停止事件.clear()
        self._发送状态()
        print_signal.textgen_running_changed.emit(False)
        if stopped:
            打印输出(f"文生图已停止：实际完成 {done}/{total} 条，成功 {success}，失败 {failed}，保存图片 {saved} 张")
        else:
            打印输出(f"文生图全部完成：共 {done}/{total} 条，成功 {success}，失败 {failed}，保存图片 {saved} 张")
class 图生图管理器:
    """图生图任务管理器：与印花提取、文生图共享 API Key、余额和并发槽位。"""
    接口地址="https://www.runninghub.cn/openapi/v2/run/ai-app/2035665027184730114"

    def __init__(self):
        self.lock=threading.RLock()
        self.任务队列=queue.Queue()
        self.停止事件=threading.Event()
        self.运行中=False
        self.总任务=0
        self.完成任务=0
        self.成功任务=0
        self.失败任务=0
        self.保存图片数=0
        self.活动任务=0
        self.KIMI密钥值=None
        self.KIMIclient=None

    def 设置KIMI密钥(self,api_key):
        api_key=str(api_key or "").strip()
        if not api_key:
            return False
        try:
            self.KIMIclient = OpenAI(
                api_key=api_key,
                base_url=ARK_BASE_URL,
            )
            self.KIMI密钥值=api_key
            return True
        except Exception as e:
            打印输出(f"Doubao视觉提示词客户端初始化失败：{e}")
            self.KIMIclient=None
            return False

    def 提示词生成(self,image_path):
        if self.KIMIclient is None:
            raise Exception("Doubao-Seed-1.6-vision客户端未初始化，请先填写有效的火山方舟API Key")
        def 等比例缩放(image_path, target_size=300):
            try:
                with Image.open(image_path) as img:
                    width, height = img.size
                    if width <= target_size and height <= target_size:
                        buffer = io.BytesIO()
                        if img.mode == 'RGBA':
                            if img.format == 'PNG' and img.mode == 'RGBA':
                                background = Image.new('RGB', img.size, (255, 255, 255))
                                background.paste(img, mask=img.split()[3] if len(img.split()) >= 4 else None)
                                img = background
                            else:
                                img = img.convert('RGB')
                        if img.format and img.format.upper() != 'JPEG':
                            img.save(buffer, format=img.format)
                        else:
                            img.save(buffer, format='JPEG', quality=85)
                        return buffer.getvalue()
                    else:
                        if width > height:
                            scale = target_size / width
                            new_width = target_size
                            new_height = int(height * scale)
                        else:
                            scale = target_size / height
                            new_width = int(width * scale)
                            new_height = target_size
                        new_width = max(1, new_width)
                        new_height = max(1, new_height)
                        img_resized = img.resize((new_width, new_height), Image.Resampling.LANCZOS)
                        if img_resized.mode == 'RGBA':
                            if img.format == 'PNG' and img_resized.mode == 'RGBA':
                                background = Image.new('RGB', img_resized.size, (255, 255, 255))
                                background.paste(img_resized,
                                                 mask=img_resized.split()[3] if len(img_resized.split()) >= 4 else None)
                                img_resized = background
                            else:
                                img_resized = img_resized.convert('RGB')
                        buffer = io.BytesIO()
                        if img.format and img.format.upper() != 'JPEG':
                            img_resized.save(buffer, format=img.format)
                        else:
                            img_resized.save(buffer, format='JPEG', quality=85)
                        return buffer.getvalue()
            except Exception as e:
                with open(image_path, "rb") as f:
                    return f.read()
        def 转为URL(image_path):
            image_data = 等比例缩放(image_path)
            base64_str = base64.b64encode(image_data).decode("utf-8")
            return f"data:image/jpeg;base64,{base64_str}"
        response = self.KIMIclient.chat.completions.create(
            model=ARK_VISION_MODEL,
            messages=[
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "image_url",
                            "image_url": {
                                "url": 转为URL(image_path),
                            }
                        },
                        {
                            "type": "text",
                            "text": 读取配置("img2img_auto_prompt_template",默认图生图AI提示词模板) or 默认图生图AI提示词模板,
                        }
                    ]
                }
            ]
        )
        try:
            threading.Thread(target=余额查看KIMI, args=(self.KIMI密钥值,)).start()
            return json.loads(response.choices[0].message.content)['reason']
        except Exception as e:
            raise Exception('提示词生成出错')

    def 启动(self,任务列表,提示词,生成数量=2,自动生成提示词=False,KIMI密钥=""):
        prompt=str(提示词 or "").strip()
        自动生成提示词=bool(自动生成提示词)
        try:
            amount=max(1,min(20,int(生成数量 or 2)))
        except:
            amount=2
        with self.lock:
            if self.运行中:
                return False,"图生图正在运行"
            raw_tasks=list(任务列表 or [])
            if 自动生成提示词:
                if not self.设置KIMI密钥(KIMI密钥):
                    return False,"请先填写有效的火山方舟 API Key"
            if not 自动生成提示词 and not prompt and not any(str(item.get("prompt","") or "").strip() for item in raw_tasks):
                return False,"提示词不能为空"
            API管理器.refresh_from_db()
            if API管理器.get_enabled_count()<=0:
                return False,"没有可用的 API Key，请先在 API Key配置 中添加、启用并刷新余额"
            self.任务队列=queue.Queue()
            for raw in raw_tasks:
                task=dict(raw)
                task_prompt=str(task.get("prompt","") or "").strip()
                task["auto_prompt"]=自动生成提示词
                task["prompt"]="" if 自动生成提示词 else (task_prompt or prompt)
                if not 自动生成提示词 and not task["prompt"]:
                    continue
                task["amount"]=amount
                self.任务队列.put(task)
            if self.任务队列.empty():
                return False,"没有可执行的图片任务"
            self.停止事件.clear()
            self.运行中=True
            self.总任务=self.任务队列.qsize()
            self.完成任务=0
            self.成功任务=0
            self.失败任务=0
            self.保存图片数=0
            self.活动任务=0
        self._发送状态()
        print_signal.img2img_running_changed.emit(True)
        打印输出(
            f"图生图已开始：共 {self.总任务} 张原图，每张生成 {amount} 张效果图；"
            f"可用Key {API管理器.get_enabled_count()} 个，共享总并发 {API管理器.get_total_concurrency()}"
        )
        threading.Thread(target=self._调度循环,name="图生图调度线程",daemon=True).start()
        return True,"已开始"

    def 停止(self):
        with self.lock:
            if not self.运行中:
                return False,"图生图当前没有运行"
            self.停止事件.set()
            移除数量=0
            while True:
                try:
                    self.任务队列.get_nowait()
                    self.任务队列.task_done()
                    移除数量+=1
                except queue.Empty:
                    break
                except:
                    break
            self.总任务=max(self.完成任务+self.活动任务,0)
        打印输出(f"已停止继续分配图生图任务，取消等待任务 {移除数量} 张；正在运行的 {self.活动任务} 张会正常完成")
        self._发送状态()
        self._检查是否结束()
        return True,"已停止继续分配"

    def 是否运行中(self):
        with self.lock:
            return bool(self.运行中)

    def _发送状态(self):
        with self.lock:
            total=int(self.总任务)
            done=int(self.完成任务)
            success=int(self.成功任务)
            failed=int(self.失败任务)
            saved=int(self.保存图片数)
        progress=0.0 if total<=0 else min(100.0,(done/total)*100.0)
        print_signal.img2img_progress_updated.emit(progress)
        print_signal.img2img_stats_updated.emit(total,done,success,failed,saved)

    def _调度循环(self):
        最后等待日志=0.0
        while True:
            try:
                with self.lock:
                    running=self.运行中
                    active=self.活动任务
                    stopped=self.停止事件.is_set()
                if not running:
                    return
                if stopped:
                    if active<=0:
                        self._结束运行()
                        return
                    time.sleep(0.1)
                    continue

                waiting=self.任务队列.qsize()
                if waiting<=0:
                    if active<=0:
                        self._结束运行()
                        return
                    time.sleep(0.08)
                    continue

                total_con=API管理器.get_total_concurrency()
                running_count=API管理器.get_running_count()
                free=max(0,total_con-running_count)
                if total_con<=0 or free<=0:
                    if total_con<=0 and time.time()-最后等待日志>5:
                        打印输出("图生图队列等待中：暂无可用 API Key 或余额不足")
                        最后等待日志=time.time()
                    time.sleep(0.12)
                    continue

                apis=API管理器.acquire_batch(min(waiting,free))
                if not apis:
                    time.sleep(0.08)
                    continue

                for api_info in apis:
                    if self.停止事件.is_set():
                        API管理器.release_api(api_info)
                        continue
                    try:
                        task=self.任务队列.get_nowait()
                    except queue.Empty:
                        API管理器.release_api(api_info)
                        break
                    with self.lock:
                        self.活动任务+=1
                    threading.Thread(
                        target=self._执行任务,
                        args=(task,api_info),
                        name=f"图生图-{task.get('task_id','')}",
                        daemon=True
                    ).start()
                time.sleep(0.02)
            except Exception as e:
                打印输出(f"图生图调度异常：{e}")
                time.sleep(0.3)

    def _执行任务(self,task,api_info):
        成功=False
        保存路径=[]
        task_key=str(task.get("task_id","") or "")
        原图路径=str(task.get("origin","") or "")
        prompt=""
        try:
            amount=max(1,min(20,int(task.get("amount",2) or 2)))
        except:
            amount=2
        url=task_key
        图片ID=[]
        api_name=api_info.get("name","未命名")
        api_id=api_info.get("id","")
        api_tail=(api_info.get("api_key","")[-6:] if api_info.get("api_key","") else "空")
        最后错误=""
        try:
            if not 原图路径 or not os.path.isfile(原图路径):
                raise Exception(f"原图文件不存在：{原图路径}")

            if bool(task.get("auto_prompt",False)):
                print_signal.task_status.emit(url,"生成提示词中")
                prompt=self.提示词生成(原图路径)
            else:
                prompt=str(task.get("prompt","") or "")

            打印输出(
                f"图生图已分配 API：【{api_name}】 ID：【{api_id}】 Key尾号：【{api_tail}】 "
                f"文件：【{os.path.basename(原图路径)}】"
            )

            # 先把本地原图上传到 RunningHub，获取工作流节点需要的图片 ID。
            print_signal.task_status.emit(url,"上传接口中")
            for upload_i in range(5):
                try:
                    with open(原图路径,'rb') as f:
                        files=[('file',(原图路径,f,'image/png'))]
                        res=requests.post(
                            "https://www.runninghub.cn/task/openapi/upload",
                            headers={'Host':'www.runninghub.cn'},
                            data={"apiKey":api_info.get("api_key","")},
                            files=files,
                            timeout=60
                        )
                    res.raise_for_status()
                    upload_json=res.json()
                    upload_data=upload_json.get("data") or {}
                    file_name=str(upload_data.get("fileName","") or "").strip()
                    file_type=str(upload_data.get("fileType","") or "").strip()
                    if not file_name:
                        raise Exception(f"上传接口未返回 fileName：{upload_json}")
                    图片ID.append([file_name,file_type])
                    打印输出(f"图生图原图上传成功：{os.path.basename(原图路径)} -> {file_name}")
                    break
                except Exception as e:
                    最后错误=str(e)
                    打印输出(
                        f"上传失败：API【{api_name}】ID【{api_id}】Key尾号【{api_tail}】 "
                        f"文件：{原图路径} 尝试：{upload_i+1}/5 错误：{e}"
                    )
                    if upload_i<4:
                        time.sleep(min(5,upload_i+1))
            else:
                打印输出(f"上传最终失败：API【{api_name}】ID【{api_id}】Key尾号【{api_tail}】 URL：{url}")
                print_signal.task_status.emit(url,"上传失败")
                raise Exception(f"上传失败：{最后错误}")

            imgid=图片ID[0]
            payload={
                "nodeInfoList":[
                    {
                        "nodeId":"66",
                        "fieldName":"image",
                        "fieldValue":imgid[0],
                        "description":"上传图片"
                    },
                    {
                        "nodeId":"63",
                        "fieldName":"prompt",
                        "fieldValue":prompt,
                        "description":"提示词"
                    },
                    {
                        "nodeId":"80",
                        "fieldName":"amount",
                        "fieldValue":str(amount),
                        "description":"出图数量"
                    }
                ],
                "instanceType":"default",
                "usePersonalQueue":"false"
            }
            headers={
                "Content-Type":"application/json",
                "Authorization":f"Bearer {api_info.get('api_key','')}"
            }

            runninghub_task_id=""
            for attempt in range(1,4):
                try:
                    print_signal.task_status.emit(url,f"提交图生图任务 {attempt}/3")
                    response=requests.post(self.接口地址,headers=headers,json=payload,timeout=(20,900))
                    body=response.json()
                    data_obj=body.get("data") if isinstance(body.get("data"),dict) else {}
                    runninghub_task_id=str(body.get("taskId") or data_obj.get("taskId") or "").strip()
                    accepted=(
                        response.status_code==200
                        and bool(runninghub_task_id)
                        and (
                            body.get("status") in ("RUNNING","SUCCESS","QUEUED")
                            or body.get("msg")=="success"
                            or body.get("code") in (0,"0",200,"200",None)
                        )
                    )
                    if accepted:
                        break
                    最后错误=f"HTTP {response.status_code}：{response.text[:800]}"
                    打印输出(f"图生图任务提交失败 {attempt}/3：{最后错误}")
                except Exception as e:
                    最后错误=str(e)
                    打印输出(f"图生图任务提交异常 {attempt}/3：{e}")
                if attempt<3:
                    time.sleep(min(5,attempt*1.5))
            if not runninghub_task_id:
                raise Exception(f"图生图任务提交失败：{最后错误}")

            print_signal.task_status.emit(url,"AI图生图中")
            result_data=None
            for wait_i in range(300):
                if wait_i % 5==0 or wait_i>=295:
                    print_signal.task_status.emit(url,f"等待结果 {wait_i+1}/300")
                conn=None
                try:
                    conn=http.client.HTTPSConnection("www.runninghub.cn",timeout=60)
                    conn.request(
                        "POST",
                        "/task/openapi/outputs",
                        json.dumps({"apiKey":api_info.get("api_key",""),"taskId":runninghub_task_id}),
                        {'Content-Type':'application/json'}
                    )
                    result=json.loads(conn.getresponse().read().decode("utf-8"))
                    if result.get("msg")=="success":
                        result_data=result.get("data") or []
                        break
                except Exception as e:
                    最后错误=str(e)
                    if wait_i % 10==0:
                        打印输出(f"图生图查询结果异常：任务【{runninghub_task_id}】 {e}")
                finally:
                    try:
                        if conn:
                            conn.close()
                    except:
                        pass
                time.sleep(1)
            if result_data is None:
                raise Exception(f"等待图生图结果超时：{最后错误}")

            保存路径=self._保存结果图片(result_data,task_key,原图路径)
            if not 保存路径:
                raise Exception("结果信息返回成功，但没有可下载的效果图")
            for path in 保存路径:
                print_signal.img2img_result_saved.emit(task_key,path)
            成功=True
            remain=API管理器.refresh_one_balance(api_info)
            print_signal.balance_updated.emit(remain if remain is not None else API管理器.get_total_balance())
            print_signal.task_status.emit(url,"图生图完成")
            打印输出(
                f"✅ 图生图完成：{os.path.basename(原图路径)}，已保存 {len(保存路径)} 张到【图生图完成】；"
                f"API：【{api_name}】余额：【{remain if remain is not None else '未知'}】RH币"
            )
        except Exception as e:
            最后错误=str(e)
            try:
                remain=API管理器.refresh_one_balance(api_info)
                print_signal.balance_updated.emit(remain if remain is not None else API管理器.get_total_balance())
            except:
                pass
            print_signal.task_status.emit(url,f"失败：{e}")
            打印输出(
                f"❌ 图生图失败：API【{api_name}】ID【{api_id}】Key尾号【{api_tail}】 "
                f"文件：【{原图路径}】 错误：{e}"
            )
        finally:
            try:
                API管理器.release_api(api_info)
            except:
                pass
            try:
                self.任务队列.task_done()
            except:
                pass
            with self.lock:
                self.活动任务=max(0,self.活动任务-1)
                self.完成任务+=1
                if 成功:
                    self.成功任务+=1
                    self.保存图片数+=len(保存路径)
                else:
                    self.失败任务+=1
            self._发送状态()
            self._检查是否结束()

    def _保存结果图片(self,results,task_key,原图路径):
        """下载图生图结果。

        RunningHub 在一次返回多张图片时可能给出 ZIP 压缩包。本方法先把响应
        写入内存，再判断真实文件格式：
        1. ZIP：只在内存中解压，只把压缩包内的图片保存到“图生图完成”；
        2. 普通图片：直接从内存保存；
        3. 压缩包本身不会写入本地磁盘。
        """
        folder=os.path.join(os.getcwd(),"图生图完成")
        os.makedirs(folder,exist_ok=True)
        saved=[]
        base=os.path.splitext(os.path.basename(原图路径))[0]
        base=re.sub(r'[^0-9A-Za-z\u4e00-\u9fff_-]+','_',base).strip('_') or "图生图"

        image_exts={"jpg","jpeg","png","webp","bmp","gif","tif","tiff","heic","heif","avif"}
        format_ext={
            "JPEG":"jpg","JPG":"jpg","PNG":"png","WEBP":"webp","BMP":"bmp",
            "GIF":"gif","TIFF":"tiff","TIF":"tif","HEIC":"heic","HEIF":"heif",
            "AVIF":"avif"
        }

        def clean_name(value,default="图片"):
            value=os.path.splitext(os.path.basename(str(value or "")))[0]
            value=re.sub(r'[^0-9A-Za-z\u4e00-\u9fff_-]+','_',value).strip('_')
            return value or default

        def detect_image_ext(data,preferred=""):
            """根据真实文件头/Pillow识别图片，避免把 ZIP 或文本误存成图片。"""
            preferred=str(preferred or "").lower().lstrip('.')
            head=data[:32]
            if head.startswith(b'\x89PNG\r\n\x1a\n'):
                return "png"
            if head.startswith(b'\xff\xd8\xff'):
                return "jpg"
            if len(head)>=12 and head[:4]==b'RIFF' and head[8:12]==b'WEBP':
                return "webp"
            if head.startswith((b'GIF87a',b'GIF89a')):
                return "gif"
            if head.startswith(b'BM'):
                return "bmp"
            if head.startswith((b'II*\x00',b'MM\x00*')):
                return "tiff"
            if len(head)>=12 and head[4:8]==b'ftyp':
                brand=head[8:12].lower()
                if brand in (b'avif',b'avis'):
                    return "avif"
                if brand in (b'heic',b'heix',b'hevc',b'hevx',b'heim',b'heis',b'heif',b'mif1',b'msf1'):
                    return "heic"
            try:
                with Image.open(io.BytesIO(data)) as img:
                    fmt=str(img.format or "").upper()
                    img.verify()
                ext=format_ext.get(fmt,"")
                if ext:
                    return ext
            except:
                pass
            return preferred if preferred in image_exts else ""

        def save_image_bytes(data,result_index,image_index,source_name="",preferred_ext=""):
            if not data:
                return ""
            ext=detect_image_ext(data,preferred_ext)
            if not ext:
                return ""
            source_base=clean_name(source_name,f"效果图{image_index}")
            filename=f"{base}_{source_base}_{time.time_ns()}_{result_index}_{image_index}.{ext}"
            path=os.path.join(folder,filename)
            with open(path,'wb') as f:
                f.write(data)
            if os.path.isfile(path) and os.path.getsize(path)>0:
                return path
            try:
                if os.path.exists(path):
                    os.remove(path)
            except:
                pass
            return ""

        for result_index,result in enumerate(list(results or []),1):
            url=str((result or {}).get("fileUrl","") or "").strip()
            if not url:
                continue

            output_type=str((result or {}).get("fileType","") or "").strip().lower().lstrip('.')
            url_match=re.search(r"\.([A-Za-z0-9]{2,5})(?:\?|$)",url)
            url_ext=url_match.group(1).lower() if url_match else ""
            preferred_ext=output_type if output_type in image_exts else url_ext

            # 整个接口响应只存在内存 BytesIO 中；不会先保存 ZIP 到本地。
            response_buffer=io.BytesIO()
            with requests.get(
                url,
                stream=True,
                timeout=(15,180),
                verify=False,
                proxies={"http":None,"https":None}
            ) as rr:
                rr.raise_for_status()
                for chunk in rr.iter_content(262144):
                    if chunk:
                        response_buffer.write(chunk)

            if response_buffer.tell()<=0:
                打印输出(f"图生图结果下载为空：{url}")
                continue

            response_buffer.seek(0)
            if zipfile.is_zipfile(response_buffer):
                response_buffer.seek(0)
                archive_saved=0
                archive_total=0
                with zipfile.ZipFile(response_buffer,'r') as archive:
                    for member_index,member in enumerate(archive.infolist(),1):
                        if member.is_dir():
                            continue
                        member_name=str(member.filename or "").replace('\\','/')
                        if not member_name or member_name.startswith('__MACOSX/') or os.path.basename(member_name).startswith('._'):
                            continue
                        # 防止异常压缩包一次在内存中展开过大的文件。
                        if member.file_size<=0 or member.file_size>300*1024*1024:
                            打印输出(f"跳过压缩包内异常文件：{member_name}，大小：{member.file_size}")
                            continue
                        archive_total+=member.file_size
                        if archive_total>1024*1024*1024:
                            打印输出(f"压缩包解压内容超过 1GB，停止继续读取：{url}")
                            break
                        try:
                            image_data=archive.read(member)
                        except Exception as e:
                            打印输出(f"读取压缩包内文件失败：{member_name}，错误：{e}")
                            continue
                        member_ext=os.path.splitext(member_name)[1].lower().lstrip('.')
                        path=save_image_bytes(
                            image_data,
                            result_index,
                            member_index,
                            source_name=member_name,
                            preferred_ext=member_ext
                        )
                        if path:
                            saved.append(path)
                            archive_saved+=1
                打印输出(f"图生图压缩包已在内存中解压：提取并保存 {archive_saved} 张图片，压缩包未写入本地")
                continue

            # 非 ZIP 响应按普通图片处理，同样先在内存中识别真实图片格式。
            image_data=response_buffer.getvalue()
            path=save_image_bytes(
                image_data,
                result_index,
                1,
                source_name=f"效果图{result_index}",
                preferred_ext=preferred_ext
            )
            if path:
                saved.append(path)
            else:
                打印输出(f"图生图返回内容既不是 ZIP，也不是支持的图片：{url}")

        return saved

    def _检查是否结束(self):
        with self.lock:
            should_end=self.运行中 and self.活动任务<=0 and (self.停止事件.is_set() or self.任务队列.empty())
        if should_end:
            self._结束运行()

    def _结束运行(self):
        with self.lock:
            if not self.运行中:
                return
            self.运行中=False
            stopped=self.停止事件.is_set()
            total=self.总任务
            done=self.完成任务
            success=self.成功任务
            failed=self.失败任务
            saved=self.保存图片数
            self.停止事件.clear()
        self._发送状态()
        print_signal.img2img_running_changed.emit(False)
        if stopped:
            打印输出(f"图生图已停止：实际完成 {done}/{total} 张，成功 {success}，失败 {failed}，保存效果图 {saved} 张")
        else:
            打印输出(f"图生图全部完成：共 {done}/{total} 张，成功 {success}，失败 {failed}，保存效果图 {saved} 张")
class 批量抠图管理器:
    """批量抠图任务管理器：与印花提取、文生图、图生图共享 API Key、余额和并发槽位。"""
    接口地址="https://www.runninghub.cn/openapi/v2/run/ai-app/1873566699474571266"

    def __init__(self):
        self.lock=threading.RLock()
        self.任务队列=queue.Queue()
        self.停止事件=threading.Event()
        self.运行中=False
        self.总任务=0
        self.完成任务=0
        self.成功任务=0
        self.失败任务=0
        self.保存图片数=0
        self.活动任务=0
        self.裁剪透明边缘=False
        self.填充到1比1=False
        self.保存抠图原结果=True
        self.保存裁剪结果=False
        self.保存1比1结果=False
        self.临时预览目录=""

    def 启动(self,任务列表,裁剪透明边缘=False,填充到1比1=False,保存抠图原结果=True,保存裁剪结果=True,保存1比1结果=True):
        with self.lock:
            if self.运行中:
                return False,"批量抠图正在运行"
            API管理器.refresh_from_db()
            if API管理器.get_enabled_count()<=0:
                return False,"没有可用的 API Key，请先在 API Key配置 中添加、启用并刷新余额"
            self.任务队列=queue.Queue()
            for raw in list(任务列表 or []):
                self.任务队列.put(dict(raw))
            if self.任务队列.empty():
                return False,"没有可执行的图片任务"
            self.停止事件.clear()
            self.运行中=True
            self.总任务=self.任务队列.qsize()
            self.完成任务=0
            self.成功任务=0
            self.失败任务=0
            self.保存图片数=0
            self.活动任务=0
            self.裁剪透明边缘=bool(裁剪透明边缘)
            self.填充到1比1=bool(填充到1比1 and self.裁剪透明边缘)
            # 没有启用后处理时原结果必须保存；启用后处理后允许自由选择保存类型。
            self.保存抠图原结果=True if not self.裁剪透明边缘 else bool(保存抠图原结果)
            self.保存裁剪结果=bool(self.裁剪透明边缘 and 保存裁剪结果)
            self.保存1比1结果=bool(self.填充到1比1 and 保存1比1结果)
            if not (self.保存抠图原结果 or self.保存裁剪结果 or self.保存1比1结果):
                self.运行中=False
                return False,"至少选择一种结果保存到本地"
            self._重建临时预览目录()
        self._发送状态()
        print_signal.cutout_running_changed.emit(True)
        处理模式="抠图原结果"
        if self.裁剪透明边缘:
            处理模式+=" + 裁剪透明边缘"
        if self.填充到1比1:
            处理模式+=" + 填充到1比1"
        保存模式=[]
        if self.保存抠图原结果:
            保存模式.append("抠图原结果")
        if self.保存裁剪结果:
            保存模式.append("裁剪透明边缘")
        if self.保存1比1结果:
            保存模式.append("填充到1比1")
        打印输出(
            f"批量抠图已开始：共 {self.总任务} 张原图；"
            f"可用Key {API管理器.get_enabled_count()} 个，共享总并发 {API管理器.get_total_concurrency()}；"
            f"生成效果：{处理模式}；保存到本地：{'、'.join(保存模式)}"
        )
        threading.Thread(target=self._调度循环,name="批量抠图调度线程",daemon=True).start()
        return True,"已开始"

    def 停止(self):
        with self.lock:
            if not self.运行中:
                return False,"批量抠图当前没有运行"
            self.停止事件.set()
            移除数量=0
            while True:
                try:
                    self.任务队列.get_nowait()
                    self.任务队列.task_done()
                    移除数量+=1
                except queue.Empty:
                    break
                except:
                    break
            self.总任务=max(self.完成任务+self.活动任务,0)
        打印输出(f"已停止继续分配批量抠图任务，取消等待任务 {移除数量} 张；正在运行的 {self.活动任务} 张会正常完成")
        self._发送状态()
        self._检查是否结束()
        return True,"已停止继续分配"

    def 是否运行中(self):
        with self.lock:
            return bool(self.运行中)

    def _发送状态(self):
        with self.lock:
            total=int(self.总任务)
            done=int(self.完成任务)
            success=int(self.成功任务)
            failed=int(self.失败任务)
            saved=int(self.保存图片数)
        progress=0.0 if total<=0 else min(100.0,(done/total)*100.0)
        print_signal.cutout_progress_updated.emit(progress)
        print_signal.cutout_stats_updated.emit(total,done,success,failed,saved)

    def _调度循环(self):
        最后等待日志=0.0
        while True:
            try:
                with self.lock:
                    running=self.运行中
                    active=self.活动任务
                    stopped=self.停止事件.is_set()
                if not running:
                    return
                if stopped:
                    if active<=0:
                        self._结束运行()
                        return
                    time.sleep(0.1)
                    continue

                waiting=self.任务队列.qsize()
                if waiting<=0:
                    if active<=0:
                        self._结束运行()
                        return
                    time.sleep(0.08)
                    continue

                total_con=API管理器.get_total_concurrency()
                running_count=API管理器.get_running_count()
                free=max(0,total_con-running_count)
                if total_con<=0 or free<=0:
                    if total_con<=0 and time.time()-最后等待日志>5:
                        打印输出("批量抠图队列等待中：暂无可用 API Key 或余额不足")
                        最后等待日志=time.time()
                    time.sleep(0.12)
                    continue

                apis=API管理器.acquire_batch(min(waiting,free))
                if not apis:
                    time.sleep(0.08)
                    continue

                for api_info in apis:
                    if self.停止事件.is_set():
                        API管理器.release_api(api_info)
                        continue
                    try:
                        task=self.任务队列.get_nowait()
                    except queue.Empty:
                        API管理器.release_api(api_info)
                        break
                    with self.lock:
                        self.活动任务+=1
                    threading.Thread(
                        target=self._执行任务,
                        args=(task,api_info),
                        name=f"批量抠图-{task.get('task_id','')}",
                        daemon=True
                    ).start()
                time.sleep(0.02)
            except Exception as e:
                打印输出(f"批量抠图调度异常：{e}")
                time.sleep(0.3)

    def _执行任务(self,task,api_info):
        成功=False
        保存路径=[]
        task_key=str(task.get("task_id","") or "")
        原图路径=str(task.get("origin","") or "")
        url=task_key
        api_name=api_info.get("name","未命名")
        api_id=api_info.get("id","")
        api_tail=(api_info.get("api_key","")[-6:] if api_info.get("api_key","") else "空")
        最后错误=""
        try:
            if not 原图路径 or not os.path.isfile(原图路径):
                raise Exception(f"原图文件不存在：{原图路径}")

            打印输出(
                f"批量抠图已分配 API：【{api_name}】 ID：【{api_id}】 Key尾号：【{api_tail}】 "
                f"文件：【{os.path.basename(原图路径)}】"
            )

            # 与图生图使用完全相同的本地图片上传接口。
            print_signal.task_status.emit(url,"上传接口中")
            file_name=""
            for upload_i in range(5):
                try:
                    with open(原图路径,'rb') as f:
                        files=[('file',(原图路径,f,'image/png'))]
                        res=requests.post(
                            "https://www.runninghub.cn/task/openapi/upload",
                            headers={'Host':'www.runninghub.cn'},
                            data={"apiKey":api_info.get("api_key","")},
                            files=files,
                            timeout=60
                        )
                    res.raise_for_status()
                    upload_json=res.json()
                    upload_data=upload_json.get("data") or {}
                    file_name=str(upload_data.get("fileName","") or "").strip()
                    if not file_name:
                        raise Exception(f"上传接口未返回 fileName：{upload_json}")
                    打印输出(f"批量抠图原图上传成功：{os.path.basename(原图路径)} -> {file_name}")
                    break
                except Exception as e:
                    最后错误=str(e)
                    打印输出(
                        f"批量抠图上传失败：API【{api_name}】ID【{api_id}】Key尾号【{api_tail}】 "
                        f"文件：{原图路径} 尝试：{upload_i+1}/5 错误：{e}"
                    )
                    if upload_i<4:
                        time.sleep(min(5,upload_i+1))
            if not file_name:
                print_signal.task_status.emit(url,"上传失败")
                raise Exception(f"上传失败：{最后错误}")

            payload={
                "nodeInfoList":[
                    {
                        "nodeId":"3",
                        "fieldName":"image",
                        "fieldValue":file_name,
                        "description":"上传图片"
                    }
                ],
                "instanceType":"default",
                "usePersonalQueue":"false"
            }
            headers={
                "Content-Type":"application/json",
                "Authorization":f"Bearer {api_info.get('api_key','')}"
            }

            runninghub_task_id=""
            for attempt in range(1,4):
                try:
                    print_signal.task_status.emit(url,f"提交抠图任务 {attempt}/3")
                    response=requests.post(self.接口地址,headers=headers,json=payload,timeout=(20,900))
                    body=response.json()
                    data_obj=body.get("data") if isinstance(body.get("data"),dict) else {}
                    runninghub_task_id=str(body.get("taskId") or data_obj.get("taskId") or "").strip()
                    accepted=(
                        response.status_code==200
                        and bool(runninghub_task_id)
                        and (
                            body.get("status") in ("RUNNING","SUCCESS","QUEUED")
                            or body.get("msg")=="success"
                            or body.get("code") in (0,"0",200,"200",None)
                        )
                    )
                    if accepted:
                        break
                    最后错误=f"HTTP {response.status_code}：{response.text[:800]}"
                    打印输出(f"批量抠图任务提交失败 {attempt}/3：{最后错误}")
                except Exception as e:
                    最后错误=str(e)
                    打印输出(f"批量抠图任务提交异常 {attempt}/3：{e}")
                if attempt<3:
                    time.sleep(min(5,attempt*1.5))
            if not runninghub_task_id:
                raise Exception(f"批量抠图任务提交失败：{最后错误}")

            # 与文生图一致，通过 outputs 接口轮询并获取结果图片列表。
            print_signal.task_status.emit(url,"AI抠图中")
            result_data=None
            for wait_i in range(100):
                if wait_i % 5==0 or wait_i>=95:
                    print_signal.task_status.emit(url,f"等待结果 {wait_i+1}/100")
                conn=None
                try:
                    conn=http.client.HTTPSConnection("www.runninghub.cn",timeout=60)
                    conn.request(
                        "POST",
                        "/task/openapi/outputs",
                        json.dumps({"apiKey":api_info.get("api_key",""),"taskId":runninghub_task_id}),
                        {'Content-Type':'application/json'}
                    )
                    result=json.loads(conn.getresponse().read().decode("utf-8"))
                    if result.get("msg")=="success":
                        result_data=result.get("data") or []
                        break
                except Exception as e:
                    最后错误=str(e)
                    if wait_i % 10==0:
                        打印输出(f"批量抠图查询结果异常：任务【{runninghub_task_id}】 {e}")
                finally:
                    try:
                        if conn:
                            conn.close()
                    except:
                        pass
                time.sleep(1)
            if result_data is None:
                raise Exception(f"等待批量抠图结果超时：{最后错误}")

            展示路径,保存路径=self._保存结果图片(result_data,task_key,原图路径)
            if not 展示路径:
                raise Exception("结果信息返回成功，但没有可下载的抠图结果")
            # 表格显示全部生成效果；未勾选保存的效果使用系统临时预览文件。
            for path in 展示路径:
                print_signal.cutout_result_saved.emit(task_key,path)
            成功=True
            remain=API管理器.refresh_one_balance(api_info)
            print_signal.balance_updated.emit(remain if remain is not None else API管理器.get_total_balance())
            print_signal.task_status.emit(url,"抠图完成")
            打印输出(
                f"✅ 批量抠图完成：{os.path.basename(原图路径)}，生成 {len(展示路径)} 张效果图，"
                f"其中 {len(保存路径)} 张已保存到【批量抠图完成】；"
                f"API：【{api_name}】余额：【{remain if remain is not None else '未知'}】RH币"
            )
        except Exception as e:
            最后错误=str(e)
            try:
                remain=API管理器.refresh_one_balance(api_info)
                print_signal.balance_updated.emit(remain if remain is not None else API管理器.get_total_balance())
            except:
                pass
            print_signal.task_status.emit(url,f"失败：{e}")
            打印输出(
                f"❌ 批量抠图失败：API【{api_name}】ID【{api_id}】Key尾号【{api_tail}】 "
                f"文件：【{原图路径}】 错误：{e}"
            )
        finally:
            try:
                API管理器.release_api(api_info)
            except:
                pass
            try:
                self.任务队列.task_done()
            except:
                pass
            with self.lock:
                self.活动任务=max(0,self.活动任务-1)
                self.完成任务+=1
                if 成功:
                    self.成功任务+=1
                    self.保存图片数+=len(保存路径)
                else:
                    self.失败任务+=1
            self._发送状态()
            self._检查是否结束()

    def 裁剪透明通道(self,保存地址,img):
        """裁掉透明图片四周 alpha=0 的空白区域，输出 PNG。"""
        try:
            if img.mode!='RGBA':
                img=img.convert('RGBA')
            alpha=img.getchannel('A')
            bbox=alpha.getbbox()
            if bbox is None:
                # 全透明图片保持原尺寸，避免生成空文件。
                if 保存地址:
                    img.save(保存地址,'PNG')
                    return True
                return False
            cropped=img.crop(bbox)
            if 保存地址:
                cropped.save(保存地址,'PNG')
                return True
            return False
        except Exception as e:
            打印输出(f"裁剪透明边缘失败：{e}")
            return False

    def 填充图片到1比1(self,原图路径,输出路径,背景颜色=(0,0,0,0)):
        """把裁剪后的透明 PNG 水平居中、底部对齐填充为 1:1。"""
        try:
            with Image.open(原图路径) as 原图:
                if 原图.mode!='RGBA':
                    原图=原图.convert('RGBA')
                else:
                    原图=原图.copy()
            原宽度,原高度=原图.size
            目标尺寸=max(原宽度,原高度)
            if 目标尺寸<=0:
                return False
            新图片=Image.new('RGBA',(目标尺寸,目标尺寸),背景颜色)
            x=(目标尺寸-原宽度)//2
            y=目标尺寸-原高度
            新图片.paste(原图,(x,y),原图)
            新图片.save(输出路径,'PNG')
            return True
        except Exception as e:
            打印输出(f"填充图片到1比1失败：{e}")
            return False

    def _清理临时预览目录(self):
        folder=str(getattr(self,"临时预览目录","") or "").strip()
        if folder and os.path.isdir(folder):
            try:
                shutil.rmtree(folder,ignore_errors=True)
            except:
                pass
        self.临时预览目录=""

    def _重建临时预览目录(self):
        self._清理临时预览目录()
        base=os.path.join(tempfile.gettempdir(),"RunningHub批量抠图预览")
        os.makedirs(base,exist_ok=True)
        self.临时预览目录=tempfile.mkdtemp(prefix="run_",dir=base)
        return self.临时预览目录

    def 清理临时预览(self):
        """程序真正退出时清理仅供表格显示、没有选择保存的临时效果图。"""
        self._清理临时预览目录()

    def _复制到输出目录(self,源路径,输出目录,文件名):
        try:
            os.makedirs(输出目录,exist_ok=True)
            target=os.path.join(输出目录,文件名)
            shutil.copy2(源路径,target)
            if os.path.isfile(target) and os.path.getsize(target)>0:
                return target
        except Exception as e:
            打印输出(f"保存批量抠图结果失败：{文件名}  {e}")
        return ""

    def _保存结果图片(self,results,task_key,原图路径):
        """
        生成所有已启用的效果，并分别处理“表格预览”和“保存到输出文件夹”。
        返回：(表格展示路径列表, 真正保存到批量抠图完成文件夹的路径列表)。
        """
        output_folder=os.path.join(os.getcwd(),"批量抠图完成")
        os.makedirs(output_folder,exist_ok=True)
        preview_folder=str(getattr(self,"临时预览目录","") or "")
        if not preview_folder or not os.path.isdir(preview_folder):
            preview_folder=self._重建临时预览目录()

        display_paths=[]
        saved_paths=[]
        base=os.path.splitext(os.path.basename(原图路径))[0]
        base=re.sub(r'[^0-9A-Za-z\u4e00-\u9fff_-]+','_',base).strip('_') or "抠图"

        for index,result in enumerate(list(results or []),1):
            url=str((result or {}).get("fileUrl","") or "").strip()
            if not url:
                continue
            output_type=str((result or {}).get("fileType","") or "").strip().lower().lstrip('.')
            if not re.fullmatch(r"[a-z0-9]{2,5}",output_type):
                m=re.search(r"\.([A-Za-z0-9]{2,5})(?:\?|$)",url)
                output_type=m.group(1).lower() if m else "png"
            unique=time.time_ns()

            original_filename=f"{base}_抠图原结果_{unique}_{index}.{output_type}"
            original_temp=os.path.join(preview_folder,original_filename)
            with requests.get(
                url,stream=True,timeout=(15,180),verify=False,
                proxies={"http":None,"https":None}
            ) as rr:
                rr.raise_for_status()
                with open(original_temp,'wb') as f:
                    for chunk in rr.iter_content(262144):
                        if chunk:
                            f.write(chunk)
            if not (os.path.isfile(original_temp) and os.path.getsize(original_temp)>0):
                try:
                    if os.path.exists(original_temp):
                        os.remove(original_temp)
                except:
                    pass
                continue

            original_display=original_temp
            if self.保存抠图原结果:
                saved_original=self._复制到输出目录(original_temp,output_folder,original_filename)
                if saved_original:
                    saved_paths.append(saved_original)
                    original_display=saved_original
            display_paths.append(original_display)

            if not self.裁剪透明边缘:
                continue

            cropped_filename=f"{base}_裁剪透明边缘_{unique}_{index}.png"
            cropped_temp=os.path.join(preview_folder,cropped_filename)
            try:
                with Image.open(original_temp) as img:
                    crop_ok=self.裁剪透明通道(cropped_temp,img)
            except Exception as e:
                crop_ok=False
                打印输出(f"读取抠图结果进行透明边缘裁剪失败：{original_temp}  {e}")
            if not crop_ok or not os.path.isfile(cropped_temp):
                continue

            cropped_display=cropped_temp
            if self.保存裁剪结果:
                saved_cropped=self._复制到输出目录(cropped_temp,output_folder,cropped_filename)
                if saved_cropped:
                    saved_paths.append(saved_cropped)
                    cropped_display=saved_cropped
            display_paths.append(cropped_display)

            if self.填充到1比1:
                square_filename=f"{base}_填充到1比1_{unique}_{index}.png"
                square_temp=os.path.join(preview_folder,square_filename)
                if self.填充图片到1比1(cropped_temp,square_temp,(0,0,0,0)) and os.path.isfile(square_temp):
                    square_display=square_temp
                    if self.保存1比1结果:
                        saved_square=self._复制到输出目录(square_temp,output_folder,square_filename)
                        if saved_square:
                            saved_paths.append(saved_square)
                            square_display=saved_square
                    display_paths.append(square_display)

        return display_paths,saved_paths

    def _检查是否结束(self):
        with self.lock:
            should_end=self.运行中 and self.活动任务<=0 and (self.停止事件.is_set() or self.任务队列.empty())
        if should_end:
            self._结束运行()

    def _结束运行(self):
        with self.lock:
            if not self.运行中:
                return
            self.运行中=False
            stopped=self.停止事件.is_set()
            total=self.总任务
            done=self.完成任务
            success=self.成功任务
            failed=self.失败任务
            saved=self.保存图片数
            self.停止事件.clear()
        self._发送状态()
        print_signal.cutout_running_changed.emit(False)
        if stopped:
            打印输出(f"批量抠图已停止：实际完成 {done}/{total} 张，成功 {success}，失败 {failed}，保存结果图 {saved} 张")
        else:
            打印输出(f"批量抠图全部完成：共 {done}/{total} 张，成功 {success}，失败 {failed}，保存结果图 {saved} 张")
class MainWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("谷歌图片下载接收器   当前AI并发数 【1】 张")
        self.resize(1180,760)
        self.url_to_row={}
        self.row_paths={}
        self.pending_status={}
        self.pending_origin={}
        self.pending_output={}
        self.pending_meta={}
        self.pending_insert_items=[]
        self.all_rows=[]
        self.current_visible_indices=[]
        self.图生图已选文件夹=""
        self.图生图全部行=[]
        self.图生图当前页行=[]
        self.图生图行索引={}
        self.图生图导入中=False
        self.图生图导入停止事件=threading.Event()
        self.图生图导入令牌=""
        self.图生图待启动任务=[]
        self.图生图导入提示词=""
        self.图生图导入生成数量=2
        self.图生图表格提示词模式=False
        self.图生图提示词映射={}
        self._img2img_output_refresh_pending=set()
        self._img2img_render_token=0
        self.批量抠图已选文件夹=""
        self.批量抠图全部行=[]
        self.批量抠图当前页行=[]
        self.批量抠图行索引={}
        self.批量抠图导入中=False
        self.批量抠图导入停止事件=threading.Event()
        self.批量抠图导入令牌=""
        self.批量抠图待启动任务=[]
        self.preview=ImagePreview()
        self.preview_row=-1
        self.preview_col=-1
        self.preview_guard=QTimer(self)
        self.preview_guard.timeout.connect(self.check_preview_still_valid)
        self.preview_guard.start(300)
        self.floating_icon=FloatingMiniIcon(self)
        self.setObjectName("Root")
        self.setStyleSheet(self.modern_style())
        self.并发数=QLineEdit(self)
        self.并发数.setValidator(QIntValidator(1,3))
        self.并发数.setPlaceholderText("AI并发数 1-3")
        self.并发数.setAlignment(Qt.AlignCenter)
        saved_concurrency=str(读取配置("concurrency","1") or "1").strip()
        if saved_concurrency not in ("1","2","3"):
            saved_concurrency="1"
        self.并发数.setText(saved_concurrency)
        self.并发数.hide()
        self.并发数.returnPressed.connect(self.on_concurrency_changed)
        self.开始按钮=QPushButton("更改并发")
        self.开始按钮.clicked.connect(self.on_concurrency_changed)
        self.开始按钮.hide()
        self.清空等待按钮=QPushButton("清空未提取")
        self.清空等待按钮.clicked.connect(self.clear_pending_tasks)
        self.失败重试按钮=QPushButton("失败重试")
        self.失败重试按钮.clicked.connect(self.retry_failed_tasks)
        self.打开成功文件夹按钮=QPushButton("打开AI成功图文件夹")
        self.打开成功文件夹按钮.clicked.connect(self.open_success_folder)
        self.导入本地图片按钮=QPushButton("导入本地图片")
        self.导入本地图片按钮.clicked.connect(self.import_local_images)
        self.复制插件代码按钮=QPushButton("读取并复制插件")
        self.复制插件代码按钮.clicked.connect(self.start_download_decode_copy)
        self.API配置按钮=QPushButton("API Key配置")
        self.API配置按钮.clicked.connect(self.open_api_config)
        self.前往runninghub网站 = QPushButton("前往runninghub网站")

        def 前往runninghub网站():
            try:
                QDesktopServices.openUrl(QUrl("https://www.runninghub.cn/"))
            except Exception as e:
                QMessageBox.warning(self, "打开失败", f"无法打开网站：{e}")

        self.前往runninghub网站.clicked.connect(前往runninghub网站)
        self.余额标签=QLabel("总余额：0 RH币")
        self.余额标签.setObjectName("BalanceLabel")
        self.任务统计=QLabel("等待：0  |  提取中：0  |  完成：0")
        self.任务统计.setObjectName("SubText")

        top_card=QFrame(); top_card.setObjectName("Card")
        top_layout=QHBoxLayout(top_card); top_layout.setContentsMargins(14,12,14,12); top_layout.setSpacing(10)
        global 提取对象名称, API_KEY, AI并发数
        提取对象名称=读取配置("extract_object","Product") or "Product"
        API_KEY=""
        try:
            AI并发数=int(saved_concurrency)
        except:
            AI并发数=1
        self.setWindowTitle(f"谷歌图片下载接收器   当前可用总并发 【{API管理器.get_total_concurrency()}】")
        self.提取对象输入=QLineEdit(self)
        self.提取对象输入.setPlaceholderText("提示词对象，例如 Product / Pattern / Logo")
        self.提取对象输入.setText(提取对象名称)
        self.提取对象输入.textChanged.connect(self.save_extract_object)

        top_layout.addWidget(QLabel("提取对象：")); top_layout.addWidget(self.提取对象输入,2)
        top_layout.addWidget(QLabel("|")); top_layout.addWidget(self.清空等待按钮); top_layout.addWidget(self.失败重试按钮); top_layout.addWidget(self.打开成功文件夹按钮); top_layout.addWidget(self.导入本地图片按钮); top_layout.addWidget(self.复制插件代码按钮); top_layout.addWidget(QLabel("|")); top_layout.addWidget(self.任务统计)

        self.图片表格=QTableWidget(0,8,self)
        self.图片表格.setHorizontalHeaderLabels(["原图","AI图","标题","销量","热销款","产品ID","API Key","状态"])
        self.图片表格.horizontalHeader().setSectionResizeMode(0,QHeaderView.Fixed)
        self.图片表格.horizontalHeader().setSectionResizeMode(1,QHeaderView.Fixed)
        self.图片表格.horizontalHeader().setSectionResizeMode(2,QHeaderView.Stretch)
        self.图片表格.horizontalHeader().setSectionResizeMode(3,QHeaderView.Fixed)
        self.图片表格.horizontalHeader().setSectionResizeMode(4,QHeaderView.Fixed)
        self.图片表格.horizontalHeader().setSectionResizeMode(5,QHeaderView.Fixed)
        self.图片表格.horizontalHeader().setSectionResizeMode(6,QHeaderView.Fixed)
        self.图片表格.horizontalHeader().setSectionResizeMode(7,QHeaderView.Fixed)
        self.图片表格.setColumnWidth(0,90)
        self.图片表格.setColumnWidth(1,90)
        self.图片表格.setColumnWidth(3,110)
        self.图片表格.setColumnWidth(4,100)
        self.图片表格.setColumnWidth(5,150)
        self.图片表格.setColumnWidth(6,150)
        self.图片表格.setColumnWidth(7,140)
        self.图片表格.verticalHeader().setVisible(False)
        self.图片表格.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.图片表格.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.图片表格.setAlternatingRowColors(True)
        self.图片表格.setIconSize(QPixmap(72,72).size())
        self.图片表格.horizontalHeader().setMinimumHeight(38)
        self.图片表格.setMouseTracking(True)
        self.图片表格.setContextMenuPolicy(Qt.CustomContextMenu)
        self.图片表格.customContextMenuRequested.connect(self.show_table_menu)
        self.图片表格.cellEntered.connect(self.show_hover_preview)
        # 保存 viewport 的固定 Python 引用。不能在 eventFilter 中反复调用
        # self.图片表格.viewport()，因为 Qt 回收界面时图片表格的 Python 包装对象
        # 可能仍存在，但底层 C++ 对象已经删除，会触发 RuntimeError。
        self._图片表格视口=self.图片表格.viewport()
        self._图片表格视口.installEventFilter(self)

        self.销量筛选输入=QLineEdit(self.图片表格.horizontalHeader())
        self.销量筛选输入.setObjectName("HeaderFilterInput")
        self.销量筛选输入.setPlaceholderText("销量>")
        self.销量筛选输入.setValidator(QIntValidator(0,999999999,self))
        self.销量筛选输入.textChanged.connect(lambda *_:self.apply_status_filter(reset_page=True))

        self.热销筛选框=NoWheelComboBox(self.图片表格.horizontalHeader())
        self.热销筛选框.addItems(["全部","是","否"])
        self.热销筛选框.view().setSpacing(6)
        self.热销筛选框.view().setMinimumWidth(96)
        self.热销筛选框.currentTextChanged.connect(lambda *_:self.apply_status_filter(reset_page=True))

        self.状态筛选框=NoWheelComboBox(self.图片表格.horizontalHeader())
        self.状态筛选框.addItems(["全部状态","成功","失败","等待中","提取中","其他状态"])
        self.状态筛选框.view().setSpacing(6)
        self.状态筛选框.view().setMinimumWidth(118)
        self.状态筛选框.currentTextChanged.connect(lambda *_:self.apply_status_filter(reset_page=True))

        self.图片表格.horizontalHeader().sectionResized.connect(lambda *args:self.position_status_filter())
        self.图片表格.horizontalHeader().sectionMoved.connect(lambda *args:self.position_status_filter())
        QTimer.singleShot(200,self.position_status_filter)

        table_card=QFrame(); table_card.setObjectName("Card")
        table_layout=QVBoxLayout(table_card); table_layout.setContentsMargins(12,12,12,12); table_layout.setSpacing(8)
        table_layout.addWidget(self.图片表格)
        self.pagination=PaginationWidget(total_items=0,page_size=100,current_page=1,parent=self)
        self.pagination.pageChanged.connect(lambda page:self.render_current_page())
        self.pagination.pageSizeChanged.connect(lambda size:self.on_page_size_changed(size))
        table_layout.addWidget(self.pagination)

        self.多行文本框=QTextEdit(self)
        self.多行文本框.setObjectName("Console")
        self.多行文本框.setPlaceholderText("日志输出")
        self.多行文本框.setAcceptDrops(True)
        self.多行文本框.setSizePolicy(QSizePolicy.Expanding,QSizePolicy.Expanding)
        self.多行文本框.setMinimumHeight(0)
        self.多行文本框.installEventFilter(self)
        self.多行文本框.setAcceptRichText(False)
        self.多行文本框.setLineWrapMode(QTextEdit.NoWrap)
        self.多行文本框.setTabChangesFocus(True)
        self.多行文本框.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOn)
        self._console_buffer=[]
        self._console_buffer_lock=threading.Lock()
        self.console_flush_timer=QTimer(self)
        self.console_flush_timer.timeout.connect(self.flush_console_logs)
        self.console_flush_timer.start(250)
        print_signal.text_printed.connect(self.enqueue_console_log)

        # 功能切换栏：API Key、余额、并发槽位和日志由四个功能共用。
        nav_card=QFrame(); nav_card.setObjectName("Card")
        nav_layout=QHBoxLayout(nav_card); nav_layout.setContentsMargins(14,10,14,10); nav_layout.setSpacing(10)
        self.印花提取切换按钮=QPushButton("印花提取")
        self.文生图切换按钮=QPushButton("文生图")
        self.图生图切换按钮=QPushButton("图生图")
        self.批量抠图切换按钮=QPushButton("批量抠图")
        self.印花提取切换按钮.setObjectName("ModeSwitch")
        self.文生图切换按钮.setObjectName("ModeSwitch")
        self.图生图切换按钮.setObjectName("ModeSwitch")
        self.批量抠图切换按钮.setObjectName("ModeSwitch")
        self.印花提取切换按钮.setProperty("active",True)
        self.文生图切换按钮.setProperty("active",False)
        self.图生图切换按钮.setProperty("active",False)
        self.批量抠图切换按钮.setProperty("active",False)
        self.印花提取切换按钮.clicked.connect(lambda:self.qiehhgnyem(0))
        self.文生图切换按钮.clicked.connect(lambda:self.qiehhgnyem(1))
        self.图生图切换按钮.clicked.connect(lambda:self.qiehhgnyem(2))
        self.批量抠图切换按钮.clicked.connect(lambda:self.qiehhgnyem(3))
        nav_layout.addWidget(self.印花提取切换按钮)
        nav_layout.addWidget(self.文生图切换按钮)
        nav_layout.addWidget(self.图生图切换按钮)
        nav_layout.addWidget(self.批量抠图切换按钮)
        nav_layout.addStretch(1)
        nav_layout.addWidget(QLabel("|"))

        nav_layout.addWidget(self.前往runninghub网站)
        nav_layout.addWidget(self.API配置按钮)
        nav_layout.addWidget(QLabel("|"))
        nav_layout.addWidget(self.余额标签)

        # 第一个页面：保留原来的印花提取界面和进度条。
        self.progress=UltraSmoothProgressBar(); self.progress.setRange(0,100)
        print_progress_card=QFrame(); print_progress_card.setObjectName("Card")
        print_progress_layout=QVBoxLayout(print_progress_card); print_progress_layout.setContentsMargins(12,10,12,10); print_progress_layout.setSpacing(6)
        print_progress_title=QLabel("印花提取进度"); print_progress_title.setObjectName("TitleSmall")
        print_progress_layout.addWidget(print_progress_title); print_progress_layout.addWidget(self.progress)
        self.印花提取页面=QWidget()
        print_page_layout=QVBoxLayout(self.印花提取页面); print_page_layout.setContentsMargins(0,0,0,0); print_page_layout.setSpacing(10)
        print_page_layout.addWidget(top_card)
        print_page_layout.addWidget(table_card,1)
        print_page_layout.addWidget(print_progress_card)

        # 第二个页面：只保留 Excel 路径、开始/停止、统计和对应进度条。
        self.文生图页面=QWidget()
        text_page_layout=QVBoxLayout(self.文生图页面); text_page_layout.setContentsMargins(0,0,0,0); text_page_layout.setSpacing(10)
        text_card=QFrame(); text_card.setObjectName("Card")
        text_layout=QVBoxLayout(text_card); text_layout.setContentsMargins(18,18,18,18); text_layout.setSpacing(14)
        text_title=QLabel("Excel 批量文生图"); text_title.setObjectName("Title")
        text_tip=QLabel("Excel列顺序：图片高度、图片宽度、图片数量、风格描述、提示词")
        text_tip.setObjectName("SubText")
        text_file_row=QHBoxLayout(); text_file_row.setSpacing(10)

        self.文生图表格输入=ExcelDropLineEdit(self)
        self.文生图表格输入.setPlaceholderText("选择 .xlsx 文件，或将 .xlsx 文件直接拖入此处")
        self.文生图表格输入.setText(读取配置("textgen_xlsx_path","") or "")
        self.文生图表格输入.fileDropped.connect(self.on_textgen_xlsx_dropped)
        self.文生图浏览按钮=QPushButton("选择.xlsx")
        self.下载Excel表格 = QPushButton("下载Excel表格")
        self.打开本地文生图文件夹 = QPushButton("打开本地文生图文件夹")
        def 下载Excel表格(
                data_rows=None,
                sheet_name="文生图模版",
                freeze_columns=5,  # 冻结前几列
                frozen_col_width=20,  # 冻结列的宽度
                header_color="D9D9D9",  # 表头颜色（浅灰）
                auto_width=True  # 是否自动调整其他列宽
        ):
            headers = ['图片高度', '图片宽度', '图片数量', '风格描述', '提示词']
            path = QFileDialog.getExistingDirectory(self, "Excel 保存位置")
            if path:
                import openpyxl
                from openpyxl.styles import PatternFill, Alignment, Font, Border, Side
                from openpyxl.utils import get_column_letter
                wb = openpyxl.Workbook()
                ws = wb.active
                ws.title = sheet_name
                # 写入表头
                ws.append(headers)
                # 表头样式
                header_fill = PatternFill(start_color=header_color, end_color=header_color, fill_type="solid")
                header_font = Font(bold=True, size=11)
                header_alignment = Alignment(horizontal='center', vertical='center')
                thin_border = Border(
                    left=Side(style='thin'),
                    right=Side(style='thin'),
                    top=Side(style='thin'),
                    bottom=Side(style='thin')
                )
                # 设置表头格式
                for col_idx in range(1, len(headers) + 1):
                    cell = ws.cell(row=1, column=col_idx)
                    cell.fill = header_fill
                    cell.font = header_font
                    cell.alignment = header_alignment
                    cell.border = thin_border
                # 写入数据
                if data_rows:
                    for row_data in data_rows:
                        ws.append(row_data)
                    # 给数据区域加边框
                    for row in ws.iter_rows(min_row=2, max_row=ws.max_row, min_col=1, max_col=len(headers)):
                        for cell in row:
                            cell.border = thin_border
                            cell.alignment = Alignment(vertical='center')
                # 冻结前N列
                if freeze_columns > 0:
                    freeze_cell = get_column_letter(freeze_columns + 1) + "1"
                    ws.freeze_panes = freeze_cell
                ws.freeze_panes = "F2"
                # 设置冻结列宽度
                for col_idx in range(1, freeze_columns + 1):
                    col_letter = get_column_letter(col_idx)
                    ws.column_dimensions[col_letter].width = frozen_col_width
                # 可选：自动调整其他列宽度
                if auto_width:
                    for col_idx in range(freeze_columns + 1, len(headers) + 1):
                        col_letter = get_column_letter(col_idx)
                        max_length = len(str(headers[col_idx - 1]))
                        if data_rows:
                            for row in data_rows:
                                if col_idx - 1 < len(row):
                                    max_length = max(max_length, len(str(row[col_idx - 1])))
                        ws.column_dimensions[col_letter].width = min(max_length + 2, 50)
                # 保存
                wb.save(os.path.join(path,f'文生图模版.xlsx'))
                print(f"✅ Excel已创建: {os.path.join(path,f'文生图模版.xlsx')}")

        def 打开本地文生图文件夹():
            folder = os.path.join(os.getcwd(), "文生图完成")
            os.makedirs(folder, exist_ok=True)
            try:
                if sys.platform.startswith("win"):
                    os.startfile(folder)
                elif sys.platform == "darwin":
                    import subprocess
                    subprocess.Popen(["open", folder])
                else:
                    import subprocess
                    subprocess.Popen(["xdg-open", folder])
                打印输出(f"已打开AI成功图文件夹：{folder}")
            except Exception as e:
                打印输出(f"打开文件夹失败：{e}")

        self.下载Excel表格.clicked.connect(下载Excel表格)
        self.打开本地文生图文件夹.clicked.connect(打开本地文生图文件夹)

        self.文生图浏览按钮.clicked.connect(self.xzwstbg)
        text_file_row.addWidget(self.文生图表格输入,1); text_file_row.addWidget(self.文生图浏览按钮)

        text_btn_row=QHBoxLayout(); text_btn_row.setSpacing(10)
        self.文生图开始按钮=QPushButton("开始文生图")
        self.文生图停止按钮=QPushButton("停止")
        self.文生图停止按钮.setEnabled(False)
        self.文生图开始按钮.clicked.connect(self.kswstyx)
        self.文生图停止按钮.clicked.connect(self.tzwstyx)
        self.文生图任务统计=QLabel("总任务：0  |  已完成：0  |  成功：0  |  失败：0  |  已保存图片：0")
        self.文生图任务统计.setObjectName("SubText")
        text_btn_row.addWidget(self.文生图开始按钮); text_btn_row.addWidget(self.文生图停止按钮)
        text_btn_row.addWidget(QLabel("|"));text_btn_row.addWidget(self.下载Excel表格)
        text_btn_row.addWidget(QLabel("|"));text_btn_row.addWidget(self.打开本地文生图文件夹)
        text_btn_row.addStretch(1);text_btn_row.addWidget(self.文生图任务统计)
        self.文生图进度=UltraSmoothProgressBar(); self.文生图进度.setRange(0,100)

        text_layout.addWidget(text_title)
        text_layout.addWidget(text_tip)
        text_layout.addLayout(text_file_row)
        text_layout.addLayout(text_btn_row)
        text_layout.addWidget(self.文生图进度)
        text_page_layout.addWidget(text_card)
        text_page_layout.addStretch(1)

        # 第三个页面：图生图。与另外两个功能共享 API 分配和底部输出日志。
        self.图生图页面=QWidget()
        img_page_layout=QVBoxLayout(self.图生图页面)
        img_page_layout.setContentsMargins(0,0,0,0)
        img_page_layout.setSpacing(10)

        img_control_card=QFrame(); img_control_card.setObjectName("Card")
        img_control_layout=QVBoxLayout(img_control_card)
        img_control_layout.setContentsMargins(16,14,16,14)
        img_control_layout.setSpacing(10)
        img_file_row=QHBoxLayout(); img_file_row.setSpacing(10)
        img_file_row.addWidget(QLabel("图片文件夹："))
        self.图生图图片输入=FolderDropLineEdit(self)
        self.图生图图片输入.setPlaceholderText("选择文件夹，或将图片文件夹直接拖入此处")
        self.图生图选择图片按钮=QPushButton("选择文件夹")
        self.图生图选择图片按钮.clicked.connect(self.select_img2img_folder)
        self.图生图图片输入.textEdited.connect(self.clear_img2img_selected_folder)
        self.图生图图片输入.folderDropped.connect(self.on_img2img_folder_dropped)
        saved_img2img_folder=读取配置("img2img_folder","") or ""
        if saved_img2img_folder and os.path.isdir(saved_img2img_folder):
            self.图生图已选文件夹=os.path.abspath(saved_img2img_folder)
            self.图生图图片输入.setText(self.图生图已选文件夹)
        img_file_row.addWidget(self.图生图图片输入,1)
        img_file_row.addWidget(self.图生图选择图片按钮)

        img_prompt_row=QHBoxLayout(); img_prompt_row.setSpacing(10)
        img_prompt_row.addWidget(QLabel("提示词："))
        self.图生图提示词输入=ExcelDropLineEdit(self)
        self.图生图提示词输入.setPlaceholderText("输入统一提示词，或拖入两列 .xlsx（图片名称、提示词）")
        self.图生图提示词输入.setText(读取配置("img2img_prompt","") or "")
        self.图生图提示词输入.fileDropped.connect(self.on_img2img_prompt_xlsx_dropped)
        self.图生图提示词输入.textEdited.connect(self.on_img2img_prompt_text_edited)
        img_prompt_row.addWidget(self.图生图提示词输入,1)
        img_prompt_row.addWidget(QLabel("生成数量："))
        self.图生图生成数量=QSpinBox(self)
        self.图生图生成数量.setObjectName("Img2ImgAmountSpin")
        self.图生图生成数量.setRange(1,20)
        try:
            saved_img2img_amount=int(读取配置("img2img_amount","2") or 2)
        except:
            saved_img2img_amount=2
        self.图生图生成数量.setValue(max(1,min(20,saved_img2img_amount)))
        self.图生图生成数量.setSuffix(" 张")
        self.图生图生成数量.setAlignment(Qt.AlignCenter)
        self.图生图生成数量.setFixedSize(112,38)
        self.图生图生成数量.setToolTip("设置每张原图需要生成的效果图数量（1-20张）")
        self.图生图生成数量.valueChanged.connect(
            lambda value:保存配置("img2img_amount",value)
        )
        img_prompt_row.addWidget(self.图生图生成数量)

        img_button_row=QHBoxLayout(); img_button_row.setSpacing(10)

        self.图生图打开本地文件夹 = QPushButton("图生图打开本地文件夹")

        def 图生图打开本地文件夹():
            folder = os.path.join(os.getcwd(), "图生图完成")
            os.makedirs(folder, exist_ok=True)
            try:
                if sys.platform.startswith("win"):
                    os.startfile(folder)
                elif sys.platform == "darwin":
                    import subprocess
                    subprocess.Popen(["open", folder])
                else:
                    import subprocess
                    subprocess.Popen(["xdg-open", folder])
                打印输出(f"已打开AI成功图文件夹：{folder}")
            except Exception as e:
                打印输出(f"打开文件夹失败：{e}")
        self.图生图打开本地文件夹.clicked.connect(图生图打开本地文件夹)

        self.图生图开始按钮=QPushButton("开始图生图")
        self.图生图停止按钮=QPushButton("停止")
        self.图生图停止按钮.setEnabled(False)
        self.图生图开始按钮.clicked.connect(self.kaishhitushengtu)
        self.图生图停止按钮.clicked.connect(self.tingzhitushengtu)
        self.图生图任务统计=QLabel("总任务：0  |  已完成：0  |  成功：0  |  失败：0  |  已保存效果图：0")
        self.图生图任务统计.setObjectName("SubText")
        self.图生图当前状态=QLabel("等待开始")
        self.图生图当前状态.setObjectName("SubText")


        def zdsctsctst(checked=None):
            try:
                checked = self.图生图AI自动生成提示词.isChecked()
                保存配置("img2img_auto_prompt_enabled", "1" if checked else "0")
                self.图生图提示词输入.setEnabled(
                    (not checked) and (not bool(getattr(self, "图生图导入中", False))) and not (
                                getattr(self, "图生图管理器", None) and self.图生图管理器.是否运行中()))
                if checked:
                    self.图生图AI自动生成提示词输入.setVisible(True)
                    self.图生图AI提示词模板按钮.setVisible(True)
                    threading.Thread(target=余额查看KIMI, args=(self.图生图AI自动生成提示词输入.text(),)).start()
                    保存配置("img2img_auto_prompt_key", self.图生图AI自动生成提示词输入.text())
                else:
                    self.图生图AI提示词模板按钮.setVisible(False)
                    self.图生图AI自动生成提示词输入.setVisible(False)
            except Exception as e:
                print(e)



        self.图生图AI自动生成提示词 = QCheckBox("自动生成提示词|方舟检测（0）")
        self.图生图AI自动生成提示词.setObjectName("CutoutOptionCheck")
        self.图生图AI自动生成提示词输入 = QLineEdit(self)
        self.图生图AI自动生成提示词输入.setPlaceholderText("火山方舟 API Key")
        self.图生图AI自动生成提示词输入.setText(读取配置("img2img_auto_prompt_key","") or "")
        self.图生图AI自动生成提示词输入.textChanged.connect(
            lambda text:保存配置("img2img_auto_prompt_key",text)
        )
        self.图生图AI自动生成提示词输入.setVisible(False)
        self.图生图AI自动生成提示词.setChecked(读取配置("img2img_auto_prompt_enabled","0")=="1")
        self.图生图AI自动生成提示词.toggled.connect(zdsctsctst)
        self.图生图AI提示词模板按钮=QPushButton("生成提示词")
        self.图生图AI提示词模板按钮.clicked.connect(self.open_img2img_auto_prompt_template_dialog)

        img_button_row.addWidget(self.图生图开始按钮);img_button_row.addWidget(self.图生图停止按钮)
        img_button_row.addWidget(QLabel("|"));img_button_row.addWidget(self.图生图打开本地文件夹)
        img_button_row.addWidget(QLabel("|"));img_button_row.addWidget(self.图生图AI自动生成提示词);img_button_row.addWidget(self.图生图AI自动生成提示词输入);img_button_row.addWidget(self.图生图AI提示词模板按钮)
        zdsctsctst()

        img_button_row.addWidget(QLabel("|")); img_button_row.addWidget(self.图生图当前状态)
        img_button_row.addStretch(1);img_button_row.addWidget(self.图生图任务统计)

        img_control_layout.addLayout(img_file_row)
        img_control_layout.addLayout(img_prompt_row)
        img_control_layout.addLayout(img_button_row)

        img_table_card=QFrame(); img_table_card.setObjectName("Card")
        img_table_layout=QVBoxLayout(img_table_card)
        img_table_layout.setContentsMargins(12,12,12,12)
        img_table_layout.setSpacing(8)
        self.图生图表格=QTableWidget(0,3,self)
        self.图生图表格.setHorizontalHeaderLabels(["原图","效果图","状态"])
        self.图生图表格.horizontalHeader().setSectionResizeMode(0,QHeaderView.Fixed)
        self.图生图表格.horizontalHeader().setSectionResizeMode(1,QHeaderView.Stretch)
        self.图生图表格.horizontalHeader().setSectionResizeMode(2,QHeaderView.Fixed)
        self.图生图表格.setColumnWidth(0,150)
        self.图生图表格.setColumnWidth(2,190)
        self.图生图表格.verticalHeader().setVisible(False)
        self.图生图表格.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.图生图表格.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.图生图表格.setAlternatingRowColors(True)
        self.图生图表格.setIconSize(QSize(72,72))
        self.图生图表格.horizontalHeader().setMinimumHeight(38)
        self.图生图表格.setMouseTracking(True)
        img_table_layout.addWidget(self.图生图表格,1)
        self.图生图分页=PaginationWidget(total_items=0,page_size=100,current_page=1,parent=self)
        self.图生图分页.pageChanged.connect(lambda page:self.render_img2img_current_page())
        self.图生图分页.pageSizeChanged.connect(self.tustshujbianhuha)
        img_table_layout.addWidget(self.图生图分页)

        img_progress_card=QFrame(); img_progress_card.setObjectName("Card")
        img_progress_layout=QVBoxLayout(img_progress_card)
        img_progress_layout.setContentsMargins(12,10,12,10)
        img_progress_layout.setSpacing(6)
        img_progress_title=QLabel("图生图进度"); img_progress_title.setObjectName("TitleSmall")
        self.图生图进度=UltraSmoothProgressBar(); self.图生图进度.setRange(0,100)
        img_progress_layout.addWidget(img_progress_title)
        img_progress_layout.addWidget(self.图生图进度)

        img_page_layout.addWidget(img_control_card)
        img_page_layout.addWidget(img_table_card,1)
        img_page_layout.addWidget(img_progress_card)


        # 第四个页面：批量抠图。共享 API Key、余额、并发槽位和底部输出日志。
        self.批量抠图页面=QWidget()
        cutout_page_layout=QVBoxLayout(self.批量抠图页面)
        cutout_page_layout.setContentsMargins(0,0,0,0)
        cutout_page_layout.setSpacing(10)

        cutout_control_card=QFrame(); cutout_control_card.setObjectName("Card")
        cutout_control_layout=QVBoxLayout(cutout_control_card)
        cutout_control_layout.setContentsMargins(16,14,16,14)
        cutout_control_layout.setSpacing(10)

        cutout_file_row=QHBoxLayout(); cutout_file_row.setSpacing(10)
        cutout_file_row.addWidget(QLabel("图片文件夹："))
        self.批量抠图图片输入=FolderDropLineEdit(self)
        self.批量抠图图片输入.setPlaceholderText("选择文件夹，或将图片文件夹直接拖入此处")
        self.批量抠图选择图片按钮=QPushButton("选择文件夹")
        self.批量抠图选择图片按钮.clicked.connect(self.select_cutout_folder)
        self.批量抠图图片输入.textEdited.connect(self.clear_cutout_selected_folder)
        self.批量抠图图片输入.folderDropped.connect(self.on_cutout_folder_dropped)
        saved_cutout_folder=读取配置("cutout_folder","") or ""
        if saved_cutout_folder and os.path.isdir(saved_cutout_folder):
            self.批量抠图已选文件夹=os.path.abspath(saved_cutout_folder)
            self.批量抠图图片输入.setText(self.批量抠图已选文件夹)
        cutout_file_row.addWidget(self.批量抠图图片输入,1)
        cutout_file_row.addWidget(self.批量抠图选择图片按钮)

        cutout_button_row=QHBoxLayout(); cutout_button_row.setSpacing(10)
        self.批量抠图打开本地文件夹=QPushButton("打开批量抠图文件夹")
        self.批量抠图打开本地文件夹.clicked.connect(self.open_cutout_output_folder)
        self.批量抠图裁剪透明边缘复选框=QCheckBox("裁剪透明边缘")
        self.批量抠图裁剪透明边缘复选框.setObjectName("CutoutOptionCheck")
        self.批量抠图裁剪透明边缘复选框.setToolTip("裁掉抠图结果四周完全透明的空白区域，并在表格中显示裁剪效果")
        self.批量抠图填充1比1复选框=QCheckBox("填充到1比1")
        self.批量抠图填充1比1复选框.setObjectName("CutoutOptionCheck")
        self.批量抠图填充1比1复选框.setToolTip("基于裁剪结果，透明背景水平居中并底部对齐填充为正方形 PNG")
        self.批量抠图填充1比1复选框.setVisible(False)

        self.批量抠图保存原结果复选框=QCheckBox("保存原结果（必选）")
        self.批量抠图保存原结果复选框.setObjectName("CutoutOptionCheck")
        self.批量抠图保存原结果复选框.setChecked(True)
        self.批量抠图保存原结果复选框.setEnabled(False)
        self.批量抠图保存原结果复选框.setToolTip("未启用裁剪时，抠图原结果必须保存；启用裁剪后可取消")
        self.批量抠图保存裁剪结果复选框=QCheckBox("保存裁剪图")
        self.批量抠图保存裁剪结果复选框.setObjectName("CutoutOptionCheck")
        self.批量抠图保存裁剪结果复选框.setChecked(True)
        self.批量抠图保存裁剪结果复选框.setVisible(False)
        self.批量抠图保存1比1结果复选框=QCheckBox("保存1:1图")
        self.批量抠图保存1比1结果复选框.setObjectName("CutoutOptionCheck")
        self.批量抠图保存1比1结果复选框.setChecked(True)
        self.批量抠图保存1比1结果复选框.setVisible(False)
        self.批量抠图全部保存复选框=QCheckBox("全部保存")
        self.批量抠图全部保存复选框.setObjectName("CutoutOptionCheck")
        self.批量抠图全部保存复选框.setVisible(False)
        self.批量抠图全部保存复选框.setToolTip("保存当前已生成的全部效果图")

        self.批量抠图裁剪透明边缘复选框.toggled.connect(self.on_cutout_crop_option_toggled)
        self.批量抠图填充1比1复选框.toggled.connect(self.on_cutout_square_option_toggled)
        self.批量抠图全部保存复选框.toggled.connect(self.on_cutout_save_all_toggled)
        self.批量抠图保存原结果复选框.toggled.connect(self.sync_cutout_save_all_checkbox)
        self.批量抠图保存裁剪结果复选框.toggled.connect(self.sync_cutout_save_all_checkbox)
        self.批量抠图保存1比1结果复选框.toggled.connect(self.sync_cutout_save_all_checkbox)
        self.批量抠图开始按钮=QPushButton("开始批量抠图")
        self.批量抠图停止按钮=QPushButton("停止")
        self.批量抠图停止按钮.setEnabled(False)
        self.批量抠图开始按钮.clicked.connect(self.kaishipiliangkoutu)
        self.批量抠图停止按钮.clicked.connect(self.tingzhipiliangkoutu)
        self.批量抠图任务统计=QLabel("总任务：0  |  已完成：0  |  成功：0  |  失败：0  |  已保存结果图：0")
        self.批量抠图任务统计.setObjectName("SubText")
        self.批量抠图当前状态=QLabel("等待开始")
        self.批量抠图当前状态.setObjectName("SubText")
        cutout_button_row.addWidget(self.批量抠图开始按钮)
        cutout_button_row.addWidget(self.批量抠图停止按钮)
        cutout_button_row.addWidget(QLabel("|"))
        cutout_button_row.addWidget(self.批量抠图打开本地文件夹)
        cutout_button_row.addWidget(QLabel("|"))
        cutout_button_row.addWidget(self.批量抠图裁剪透明边缘复选框)
        cutout_button_row.addWidget(self.批量抠图填充1比1复选框)
        cutout_button_row.addWidget(QLabel("|"))
        cutout_button_row.addWidget(self.批量抠图保存原结果复选框)
        cutout_button_row.addWidget(self.批量抠图保存裁剪结果复选框)
        cutout_button_row.addWidget(self.批量抠图保存1比1结果复选框)
        cutout_button_row.addWidget(self.批量抠图全部保存复选框)
        cutout_button_row.addWidget(QLabel("|"))
        cutout_button_row.addWidget(self.批量抠图当前状态)
        cutout_button_row.addStretch(1)
        cutout_button_row.addWidget(self.批量抠图任务统计)

        cutout_control_layout.addLayout(cutout_file_row)
        cutout_control_layout.addLayout(cutout_button_row)

        cutout_table_card=QFrame(); cutout_table_card.setObjectName("Card")
        cutout_table_layout=QVBoxLayout(cutout_table_card)
        cutout_table_layout.setContentsMargins(12,12,12,12)
        cutout_table_layout.setSpacing(8)
        self.批量抠图表格=QTableWidget(0,3,self)
        self.批量抠图表格.setHorizontalHeaderLabels(["原图","抠图结果 / 裁剪 / 1:1","状态"])
        self.批量抠图表格.horizontalHeader().setSectionResizeMode(0,QHeaderView.Fixed)
        self.批量抠图表格.horizontalHeader().setSectionResizeMode(1,QHeaderView.Stretch)
        self.批量抠图表格.horizontalHeader().setSectionResizeMode(2,QHeaderView.Fixed)
        self.批量抠图表格.setColumnWidth(0,150)
        self.批量抠图表格.setColumnWidth(2,190)
        self.批量抠图表格.verticalHeader().setVisible(False)
        self.批量抠图表格.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.批量抠图表格.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.批量抠图表格.setAlternatingRowColors(True)
        self.批量抠图表格.setIconSize(QSize(72,72))
        self.批量抠图表格.horizontalHeader().setMinimumHeight(38)
        self.批量抠图表格.setMouseTracking(True)
        cutout_table_layout.addWidget(self.批量抠图表格,1)
        self.批量抠图分页=PaginationWidget(total_items=0,page_size=100,current_page=1,parent=self)
        self.批量抠图分页.pageChanged.connect(lambda page:self.render_cutout_current_page())
        self.批量抠图分页.pageSizeChanged.connect(self.cutout_page_size_changed)
        cutout_table_layout.addWidget(self.批量抠图分页)

        cutout_progress_card=QFrame(); cutout_progress_card.setObjectName("Card")
        cutout_progress_layout=QVBoxLayout(cutout_progress_card)
        cutout_progress_layout.setContentsMargins(12,10,12,10)
        cutout_progress_layout.setSpacing(6)
        cutout_progress_title=QLabel("批量抠图进度"); cutout_progress_title.setObjectName("TitleSmall")
        self.批量抠图进度=UltraSmoothProgressBar(); self.批量抠图进度.setRange(0,100)
        cutout_progress_layout.addWidget(cutout_progress_title)
        cutout_progress_layout.addWidget(self.批量抠图进度)

        cutout_page_layout.addWidget(cutout_control_card)
        cutout_page_layout.addWidget(cutout_table_card,1)
        cutout_page_layout.addWidget(cutout_progress_card)

        self.功能页面=QStackedWidget(self)
        self.功能页面.addWidget(self.印花提取页面)
        self.功能页面.addWidget(self.文生图页面)
        self.功能页面.addWidget(self.图生图页面)
        self.功能页面.addWidget(self.批量抠图页面)
        self.功能页面.setCurrentIndex(0)

        # 控制台放在页面栈外，四个功能共用。
        bottom_card=QFrame(); bottom_card.setObjectName("Card")
        bottom_card.setMinimumHeight(0)
        bottom_card.setSizePolicy(QSizePolicy.Expanding,QSizePolicy.Ignored)
        bottom_layout=QVBoxLayout(bottom_card); bottom_layout.setContentsMargins(12,12,12,12)
        bottom_title=QLabel("输出日志"); bottom_title.setObjectName("TitleSmall")
        bottom_layout.addWidget(bottom_title); bottom_layout.addWidget(self.多行文本框)

        layout=QVBoxLayout(); layout.setContentsMargins(14,14,14,14); layout.setSpacing(12)
        self.日志分割器=QSplitter(Qt.Vertical,self)
        self.日志分割器.setObjectName("LogSplitter")
        self.日志分割器.setChildrenCollapsible(True)
        self.日志分割器.addWidget(self.功能页面)
        self.日志分割器.addWidget(bottom_card)
        self.日志分割器.setStretchFactor(0,7)
        self.日志分割器.setStretchFactor(1,3)
        self.日志分割器.setCollapsible(0,False)
        self.日志分割器.setCollapsible(1,True)
        self.日志分割器.setSizes([620,180])
        layout.addWidget(nav_card)
        layout.addWidget(self.日志分割器,1)
        self.setLayout(layout)

        self.insert_timer=QTimer(self); self.insert_timer.timeout.connect(self.flush_table_insert); self.insert_timer.start(80)
        self.img2img_output_refresh_timer=QTimer(self)
        self.img2img_output_refresh_timer.setSingleShot(True)
        self.img2img_output_refresh_timer.timeout.connect(self.flush_img2img_output_refresh)
        print_signal.batch_received.connect(self.enqueue_table_rows)
        print_signal.task_started.connect(self.mark_task_started)
        print_signal.task_finished.connect(self.mark_task_finished)
        print_signal.task_status.connect(self.update_task_status)
        print_signal.task_api_assigned.connect(self.update_task_api_assigned)
        print_signal.bulk_clear_done.connect(self.on_bulk_clear_done)
        print_signal.retry_row_update.connect(self.on_retry_row_update)
        print_signal.bulk_retry_done.connect(self.on_bulk_retry_done)
        print_signal.progress_updated.connect(self.update_progress)
        print_signal.balance_updated.connect(self.update_balance_label)
        print_signal.decode_copy_done.connect(self.on_decode_copy_done)
        print_signal.textgen_progress_updated.connect(self.update_textgen_progress)
        print_signal.textgen_stats_updated.connect(self.update_textgen_stats)
        print_signal.textgen_running_changed.connect(self.on_textgen_running_changed)
        print_signal.textgen_file_loaded.connect(self.on_textgen_file_loaded)
        print_signal.img2img_progress_updated.connect(self.update_img2img_progress)
        print_signal.img2img_stats_updated.connect(self.update_img2img_stats)
        print_signal.img2img_running_changed.connect(self.on_img2img_running_changed)
        print_signal.img2img_result_saved.connect(self.on_img2img_result_saved)
        print_signal.img2img_import_batch.connect(self.on_img2img_import_batch)
        print_signal.img2img_import_finished.connect(self.on_img2img_import_finished)
        print_signal.cutout_progress_updated.connect(self.update_cutout_progress)
        print_signal.cutout_stats_updated.connect(self.update_cutout_stats)
        print_signal.cutout_running_changed.connect(self.on_cutout_running_changed)
        print_signal.cutout_result_saved.connect(self.on_cutout_result_saved)
        print_signal.cutout_import_batch.connect(self.on_cutout_import_batch)
        print_signal.cutout_import_finished.connect(self.on_cutout_import_finished)
        yingcang.text_printed.connect(self.append_to_textedit_yc)
        xianshid.text_printed.connect(self.append_to_textedit_xs)
        self._pending_filter_reset=False
        self.status_refresh_timer=QTimer(self)
        self.status_refresh_timer.setSingleShot(True)
        self.status_refresh_timer.timeout.connect(self.flush_stats_filter_update)
        self.文生图管理器=文生图管理器()
        self.图生图管理器=图生图管理器()
        self.批量抠图管理器=批量抠图管理器()
        global 图片接收器实例
        图片接收器实例=ImageReceiver()
        # API余额更新统一走 print_signal.balance_updated / 定时刷新，避免跨线程直接刷新界面
        QTimer.singleShot(200,self.update_api_summary)
        QTimer.singleShot(300, self.refresh_balance_async)
        # 定时显示真实 API 运行槽位，避免只看当前分页中的 API Key 单元格而误判并发数。
        self.api_summary_timer=QTimer(self)
        self.api_summary_timer.timeout.connect(self.update_api_summary)
        self.api_summary_timer.start(500)

        def yegxtst(aaa):
            # 修改复选框文本
            self.图生图AI自动生成提示词.setText(f"自动生成提示词|方舟检测（{aaa}）")
        yuercakang.text_printed.connect(yegxtst)

    def qiehhgnyem(self,index):
        try:
            index=max(0,min(3,int(index)))
        except:
            index=0
        self.功能页面.setCurrentIndex(index)
        for btn,active in (
            (self.印花提取切换按钮,index==0),
            (self.文生图切换按钮,index==1),
            (self.图生图切换按钮,index==2),
            (self.批量抠图切换按钮,index==3)
        ):
            btn.setProperty("active",active)
            btn.style().unpolish(btn)
            btn.style().polish(btn)
            btn.update()
        if index==0:
            QTimer.singleShot(50,self.position_status_filter)
        elif index==2:
            QTimer.singleShot(20,self.render_img2img_current_page)
        elif index==3:
            QTimer.singleShot(20,self.render_cutout_current_page)


    def _set_checkbox_checked_without_signal(self,checkbox,checked):
        checkbox.blockSignals(True)
        try:
            checkbox.setChecked(bool(checked))
        finally:
            checkbox.blockSignals(False)

    def on_cutout_crop_option_toggled(self,checked):
        checked=bool(checked)
        self.批量抠图填充1比1复选框.setVisible(checked)
        self.批量抠图保存裁剪结果复选框.setVisible(checked)
        self.批量抠图全部保存复选框.setVisible(checked)
        self.批量抠图保存原结果复选框.setEnabled(checked)
        self.批量抠图保存原结果复选框.setText("保存原结果" if checked else "保存原结果（必选）")
        if not checked:
            self._set_checkbox_checked_without_signal(self.批量抠图填充1比1复选框,False)
            self._set_checkbox_checked_without_signal(self.批量抠图保存原结果复选框,True)
            self._set_checkbox_checked_without_signal(self.批量抠图保存裁剪结果复选框,False)
            self._set_checkbox_checked_without_signal(self.批量抠图保存1比1结果复选框,False)
            self.批量抠图保存1比1结果复选框.setVisible(False)
            self._set_checkbox_checked_without_signal(self.批量抠图全部保存复选框,False)
        else:
            if not self.批量抠图保存裁剪结果复选框.isChecked():
                self._set_checkbox_checked_without_signal(self.批量抠图保存裁剪结果复选框,True)
        self.sync_cutout_save_all_checkbox()
        if hasattr(self,"批量抠图表格"):
            self.批量抠图表格.viewport().update()

    def on_cutout_square_option_toggled(self,checked):
        checked=bool(checked and self.批量抠图裁剪透明边缘复选框.isChecked())
        self.批量抠图保存1比1结果复选框.setVisible(checked)
        if checked and not self.批量抠图保存1比1结果复选框.isChecked():
            self._set_checkbox_checked_without_signal(self.批量抠图保存1比1结果复选框,True)
        elif not checked:
            self._set_checkbox_checked_without_signal(self.批量抠图保存1比1结果复选框,False)
        self.sync_cutout_save_all_checkbox()

    def on_cutout_save_all_toggled(self,checked):
        if not self.批量抠图裁剪透明边缘复选框.isChecked():
            return
        checked=bool(checked)
        self._set_checkbox_checked_without_signal(self.批量抠图保存原结果复选框,checked)
        self._set_checkbox_checked_without_signal(self.批量抠图保存裁剪结果复选框,checked)
        if self.批量抠图填充1比1复选框.isChecked():
            self._set_checkbox_checked_without_signal(self.批量抠图保存1比1结果复选框,checked)

    def sync_cutout_save_all_checkbox(self,*args):
        if not hasattr(self,"批量抠图全部保存复选框"):
            return
        if not self.批量抠图裁剪透明边缘复选框.isChecked():
            self._set_checkbox_checked_without_signal(self.批量抠图全部保存复选框,False)
            return
        all_checked=(
            self.批量抠图保存原结果复选框.isChecked()
            and self.批量抠图保存裁剪结果复选框.isChecked()
            and (
                not self.批量抠图填充1比1复选框.isChecked()
                or self.批量抠图保存1比1结果复选框.isChecked()
            )
        )
        self._set_checkbox_checked_without_signal(self.批量抠图全部保存复选框,all_checked)

    def clear_cutout_selected_folder(self,*args):
        self.批量抠图已选文件夹=""

    def _set_cutout_folder(self,folder):
        folder=os.path.abspath(os.path.expanduser(str(folder or "").strip().strip('"')))
        if not os.path.isdir(folder):
            QMessageBox.warning(self,"文件夹无效","请选择或拖入一个有效的图片文件夹。")
            return False
        self.批量抠图已选文件夹=folder
        self.批量抠图图片输入.setText(folder)
        保存配置("cutout_folder",folder)
        self.批量抠图当前状态.setText("已选择图片文件夹，点击开始后分批读取")
        打印输出(f"批量抠图图片文件夹：{folder}")
        return True

    def select_cutout_folder(self):
        start_path=self.批量抠图已选文件夹 or self.批量抠图图片输入.text().strip() or 读取配置("cutout_folder","") or os.getcwd()
        if not os.path.isdir(start_path):
            start_path=os.getcwd()
        folder=QFileDialog.getExistingDirectory(
            self,
            "选择批量抠图图片文件夹",
            start_path,
            QFileDialog.ShowDirsOnly | QFileDialog.DontResolveSymlinks
        )
        if folder:
            self._set_cutout_folder(folder)

    def on_cutout_folder_dropped(self,folder):
        self._set_cutout_folder(folder)

    def open_cutout_output_folder(self):
        folder=os.path.join(os.getcwd(),"批量抠图完成")
        os.makedirs(folder,exist_ok=True)
        try:
            if sys.platform.startswith("win"):
                os.startfile(folder)
            elif sys.platform=="darwin":
                import subprocess
                subprocess.Popen(["open",folder])
            else:
                import subprocess
                subprocess.Popen(["xdg-open",folder])
            打印输出(f"已打开批量抠图完成文件夹：{folder}")
        except Exception as e:
            打印输出(f"打开批量抠图文件夹失败：{e}")

    def kaishipiliangkoutu(self):
        if bool(getattr(self,"批量抠图导入中",False)):
            打印输出("提示：批量抠图正在分批导入图片。")
            return
        if getattr(self,"批量抠图管理器",None) and self.批量抠图管理器.是否运行中():
            打印输出("提示：批量抠图正在运行。")
            return

        folder=self.批量抠图已选文件夹 or self.批量抠图图片输入.text().strip().strip('"')
        folder=os.path.abspath(os.path.expanduser(folder)) if folder else ""
        if not folder or not os.path.isdir(folder):
            QMessageBox.warning(self,"没有图片","请先选择或拖入有效的图片文件夹。")
            return

        API管理器.refresh_from_db()
        if API管理器.get_enabled_count()<=0:
            QMessageBox.warning(self,"没有可用API Key","请先打开 API Key配置，添加并启用 Key，然后刷新余额。")
            return

        保存配置("cutout_folder",folder)
        self.批量抠图导入令牌=str(time.time_ns())
        self.批量抠图待启动任务=[]
        self.批量抠图全部行=[]
        self.批量抠图当前页行=[]
        self.批量抠图行索引={}
        self.批量抠图导入停止事件.clear()
        self.批量抠图导入中=True

        self.批量抠图分页.current_page=1
        self.批量抠图分页.setTotalItems(0)
        self.批量抠图表格.setRowCount(0)
        self.批量抠图进度.setValueSmoothly(0,100)
        self.批量抠图任务统计.setText("总任务：0  |  已完成：0  |  成功：0  |  失败：0  |  已保存结果图：0")
        self.批量抠图当前状态.setText("正在分批读取图片...")
        self.on_cutout_running_changed(False)

        打印输出(f"开始分批读取批量抠图文件夹：{folder}")
        threading.Thread(
            target=self._scan_cutout_folder_in_batches,
            args=(folder,self.批量抠图导入令牌),
            name="批量抠图图片分批导入线程",
            daemon=True
        ).start()

    def _scan_cutout_folder_in_batches(self,folder,run_token,batch_size=12):
        """后台扫描批量抠图文件夹，每批写入少量图片，避免大文件夹卡住界面。"""
        exts=(".jpg",".jpeg",".png",".webp",".bmp",".tif",".tiff",".heic",".heif")
        batch=[]
        total=0
        error=""
        try:
            for root,dirs,names in os.walk(folder):
                if self.批量抠图导入停止事件.is_set():
                    break
                dirs.sort()
                for name in sorted(names):
                    if self.批量抠图导入停止事件.is_set():
                        break
                    if not name.lower().endswith(exts):
                        continue
                    path=os.path.join(root,name)
                    if not os.path.isfile(path):
                        continue
                    total+=1
                    batch.append({
                        "task_id":f"cutout-{run_token}-{total}",
                        "origin":os.path.abspath(path)
                    })
                    if len(batch)>=batch_size:
                        print_signal.cutout_import_batch.emit({"token":run_token,"items":batch})
                        batch=[]
                        time.sleep(0.015)
            if batch:
                print_signal.cutout_import_batch.emit({"token":run_token,"items":batch})
        except Exception as e:
            error=str(e)
        print_signal.cutout_import_finished.emit({
            "token":run_token,
            "total":total,
            "stopped":self.批量抠图导入停止事件.is_set(),
            "error":error
        })

    def _append_cutout_import_rows(self,old_total,new_total):
        if new_total<=old_total:
            return
        page=self.批量抠图分页.getCurrentPage()
        page_size=self.批量抠图分页.getPageSize()
        start=(page-1)*page_size
        end=start+page_size
        add_start=max(old_total,start)
        add_end=min(new_total,end)
        if add_start>=add_end:
            self.批量抠图当前页行=self.批量抠图全部行[start:min(new_total,end)]
            return
        visible_count=max(0,min(new_total,end)-start)
        if self.批量抠图表格.rowCount()<visible_count:
            self.批量抠图表格.setRowCount(visible_count)
        self.批量抠图表格.setUpdatesEnabled(False)
        try:
            for global_index in range(add_start,add_end):
                row=global_index-start
                data=self.批量抠图全部行[global_index]
                self.批量抠图表格.setRowHeight(row,104)
                self.批量抠图表格.setCellWidget(row,0,self.make_cutout_thumbnail_widget(data.get("origin",""),"原图"))
                self.批量抠图表格.setCellWidget(row,1,self.make_cutout_outputs_widget(data.get("outputs",[])))
                self.批量抠图表格.setItem(row,2,self.make_status_item(str(data.get("status","等待中") or "等待中")))
        finally:
            self.批量抠图表格.setUpdatesEnabled(True)
            self.批量抠图表格.viewport().update()
        self.批量抠图当前页行=self.批量抠图全部行[start:min(new_total,end)]

    def on_cutout_import_batch(self,payload):
        try:
            payload=dict(payload or {})
            if str(payload.get("token",""))!=str(getattr(self,"批量抠图导入令牌","")):
                return
            if not bool(getattr(self,"批量抠图导入中",False)):
                return
            items=list(payload.get("items") or [])
            if not items:
                return
            old_total=len(self.批量抠图全部行)
            for item in items:
                task_id=str(item.get("task_id","") or "")
                origin=str(item.get("origin","") or "")
                if not task_id or not origin:
                    continue
                task={"task_id":task_id,"origin":origin}
                self.批量抠图待启动任务.append(task)
                row_data={"task_id":task_id,"origin":origin,"outputs":[],"status":"等待分配 API"}
                self.批量抠图全部行.append(row_data)
                self.批量抠图行索引[task_id]=row_data
            new_total=len(self.批量抠图全部行)
            self.批量抠图分页.setTotalItems(new_total)
            self._append_cutout_import_rows(old_total,new_total)
            self.批量抠图当前状态.setText(f"分批导入中：已读取 {new_total} 张")
            self.批量抠图任务统计.setText(
                f"总任务：{new_total}  |  已完成：0  |  成功：0  |  失败：0  |  已保存结果图：0"
            )
        except Exception as e:
            打印输出(f"批量抠图分批写入表格失败：{e}")

    def on_cutout_import_finished(self,payload):
        payload=dict(payload or {})
        if str(payload.get("token",""))!=str(getattr(self,"批量抠图导入令牌","")):
            return
        self.批量抠图导入中=False
        total=len(self.批量抠图待启动任务)
        stopped=bool(payload.get("stopped",False))
        error=str(payload.get("error","") or "")
        if stopped:
            self.批量抠图当前状态.setText(f"已停止导入，共读取 {total} 张")
            打印输出(f"批量抠图图片导入已停止：已分批读取 {total} 张，未开始 API 任务")
            self.on_cutout_running_changed(False)
            return
        if error:
            self.批量抠图当前状态.setText("导入失败")
            QMessageBox.warning(self,"批量抠图导入失败",error)
            打印输出(f"批量抠图图片分批导入失败：{error}")
            self.on_cutout_running_changed(False)
            return
        if total<=0:
            self.批量抠图当前状态.setText("文件夹内没有支持的图片")
            QMessageBox.warning(self,"没有图片","所选文件夹及子文件夹内没有支持的图片格式。")
            self.on_cutout_running_changed(False)
            return
        self.批量抠图当前状态.setText(f"导入完成：{total} 张，准备分配 API")
        打印输出(f"批量抠图图片分批导入完成：共 {total} 张，开始分配 API")
        裁剪透明边缘=bool(self.批量抠图裁剪透明边缘复选框.isChecked())
        填充到1比1=bool(裁剪透明边缘 and self.批量抠图填充1比1复选框.isChecked())
        保存抠图原结果=True if not 裁剪透明边缘 else bool(self.批量抠图保存原结果复选框.isChecked())
        保存裁剪结果=bool(裁剪透明边缘 and self.批量抠图保存裁剪结果复选框.isChecked())
        保存1比1结果=bool(填充到1比1 and self.批量抠图保存1比1结果复选框.isChecked())
        if not (保存抠图原结果 or 保存裁剪结果 or 保存1比1结果):
            QMessageBox.warning(self,"没有选择保存结果","请至少勾选一种需要保存到本地的结果图。")
            self.批量抠图当前状态.setText("请选择至少一种保存结果")
            self.on_cutout_running_changed(False)
            return
        ok,msg=self.批量抠图管理器.启动(
            list(self.批量抠图待启动任务),
            裁剪透明边缘=裁剪透明边缘,
            填充到1比1=填充到1比1,
            保存抠图原结果=保存抠图原结果,
            保存裁剪结果=保存裁剪结果,
            保存1比1结果=保存1比1结果
        )
        if not ok:
            QMessageBox.warning(self,"无法开始批量抠图",msg)
            打印输出(f"批量抠图无法开始：{msg}")
            self.on_cutout_running_changed(False)

    def tingzhipiliangkoutu(self):
        if bool(getattr(self,"批量抠图导入中",False)):
            self.批量抠图导入停止事件.set()
            self.批量抠图停止按钮.setEnabled(False)
            self.批量抠图当前状态.setText("正在停止图片导入...")
            打印输出("正在停止批量抠图图片分批导入...")
            return
        if getattr(self,"批量抠图管理器",None) and self.批量抠图管理器.是否运行中():
            ok,msg=self.批量抠图管理器.停止()
            if ok:
                self.批量抠图停止按钮.setEnabled(False)
                self.批量抠图当前状态.setText("已停止继续分配，运行中的任务正在收尾")
                for data in self.批量抠图全部行:
                    status=str(data.get("status","") or "")
                    if status in ("等待分配 API","等待中") or status.startswith("提交抠图任务"):
                        data["status"]="已停止"
                self.render_cutout_current_page()
            else:
                打印输出(f"批量抠图停止失败：{msg}")
            return
        打印输出("提示：批量抠图当前没有运行。")

    def make_cutout_thumbnail_widget(self,path,title="原图"):
        """复制图生图缩略图放大预览逻辑，用于批量抠图原图列。"""
        path=str(path or "")
        container=QWidget(self.批量抠图表格)
        layout=QHBoxLayout(container)
        layout.setContentsMargins(6,3,6,3)
        layout.setSpacing(0)
        layout.addStretch(1)
        preview=HoverImageLabel(
            path,self.preview,container,size=72,
            tooltip_text=f"{title}\n{path}" if path else title
        )
        pix=self._load_img2img_preview_pixmap(path,68)
        if not pix.isNull():
            preview.setPixmap(pix)
        else:
            preview.setCursor(Qt.ArrowCursor)
            preview.setText("预览失败")
        layout.addWidget(preview,0,Qt.AlignCenter)
        layout.addStretch(1)
        return container

    def _cutout_output_info(self,entry,index=1):
        if isinstance(entry,dict):
            path=str(entry.get("path","") or "")
            label=str(entry.get("label","") or "").strip()
        else:
            path=str(entry or "")
            label=""
        filename=os.path.basename(path)
        if not label:
            if "_填充到1比1_" in filename:
                label="填充到1比1"
            elif "_裁剪透明边缘_" in filename:
                label="裁剪透明边缘"
            else:
                label="抠图原结果"
        return path,label

    def make_cutout_outputs_widget(self,outputs):
        """第二列横向并排显示抠图原结果、裁剪图和 1:1 图，全部支持悬停放大。"""
        items=[]
        for index,entry in enumerate(list(outputs or []),1):
            path,label=self._cutout_output_info(entry,index)
            if path and os.path.isfile(path):
                items.append((path,label))
        scroll=QScrollArea(self.批量抠图表格)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        scroll.setStyleSheet("QScrollArea{background:transparent;border:none;} QScrollArea>QWidget>QWidget{background:transparent;}")
        content=QWidget()
        row_layout=QHBoxLayout(content)
        row_layout.setContentsMargins(6,3,6,3)
        row_layout.setSpacing(10)
        for index,(path,label) in enumerate(items,1):
            item_box=QWidget(content)
            item_layout=QVBoxLayout(item_box)
            item_layout.setContentsMargins(0,0,0,0)
            item_layout.setSpacing(2)
            preview=HoverImageLabel(
                path,self.preview,item_box,size=68,
                tooltip_text=f"{label}\n{path}"
            )
            pix=self._load_img2img_preview_pixmap(path,64)
            if not pix.isNull():
                preview.setPixmap(pix)
            else:
                preview.setCursor(Qt.ArrowCursor)
                preview.setText("预览失败")
            name_label=QLabel(label)
            name_label.setAlignment(Qt.AlignCenter)
            name_label.setStyleSheet("color:#64748B;font-size:10px;font-weight:800;background:transparent;")
            name_label.setToolTip(path)
            item_layout.addWidget(preview,0,Qt.AlignCenter)
            item_layout.addWidget(name_label,0,Qt.AlignCenter)
            row_layout.addWidget(item_box,0,Qt.AlignVCenter)
        if not items:
            empty=QLabel("等待抠图结果")
            empty.setAlignment(Qt.AlignCenter)
            empty.setStyleSheet("color:#94A3B8;font-weight:700;")
            row_layout.addWidget(empty)
        row_layout.addStretch(1)
        content.setMinimumWidth(max(140,len(items)*106+18))
        scroll.setWidget(content)
        return scroll

    def _refresh_cutout_visible_row(self,task_id):
        task_id=str(task_id or "")
        for row,data in enumerate(getattr(self,"批量抠图当前页行",[]) or []):
            if str(data.get("task_id","") or "")==task_id:
                self.批量抠图表格.setCellWidget(row,1,self.make_cutout_outputs_widget(data.get("outputs",[])))
                self.批量抠图表格.setItem(row,2,self.make_status_item(str(data.get("status","等待中") or "等待中")))
                self.批量抠图表格.viewport().update()
                return True
        return False

    def render_cutout_current_page(self):
        if not hasattr(self,"批量抠图表格"):
            return
        total=len(self.批量抠图全部行)
        if self.批量抠图分页.total_items!=total:
            self.批量抠图分页.setTotalItems(total)
        page=self.批量抠图分页.getCurrentPage()
        size=self.批量抠图分页.getPageSize()
        start=(page-1)*size
        rows=self.批量抠图全部行[start:start+size]
        self.批量抠图当前页行=rows
        self.批量抠图表格.setUpdatesEnabled(False)
        try:
            self.批量抠图表格.setRowCount(0)
            for row,data in enumerate(rows):
                self.批量抠图表格.insertRow(row)
                self.批量抠图表格.setRowHeight(row,104)
                self.批量抠图表格.setCellWidget(row,0,self.make_cutout_thumbnail_widget(data.get("origin",""),"原图"))
                self.批量抠图表格.setCellWidget(row,1,self.make_cutout_outputs_widget(data.get("outputs",[])))
                self.批量抠图表格.setItem(row,2,self.make_status_item(str(data.get("status","等待中") or "等待中")))
        finally:
            self.批量抠图表格.setUpdatesEnabled(True)
            self.批量抠图表格.viewport().update()

    def cutout_page_size_changed(self,size):
        self.批量抠图分页.current_page=1
        self.render_cutout_current_page()

    def update_cutout_progress(self,value):
        self.批量抠图进度.setValueSmoothly(float(value),150)

    def update_cutout_stats(self,total,done,success,failed,saved):
        self.批量抠图任务统计.setText(
            f"总任务：{total}  |  已完成：{done}  |  成功：{success}  |  失败：{failed}  |  已保存结果图：{saved}"
        )
        self.update_api_summary()

    def on_cutout_running_changed(self,running):
        running=bool(running)
        importing=bool(getattr(self,"批量抠图导入中",False))
        busy=running or importing
        self.批量抠图开始按钮.setEnabled(not busy)
        self.批量抠图停止按钮.setEnabled(busy)
        self.批量抠图选择图片按钮.setEnabled(not busy)
        self.批量抠图图片输入.setEnabled(not busy)
        self.批量抠图裁剪透明边缘复选框.setEnabled(not busy)
        self.批量抠图填充1比1复选框.setEnabled(not busy)
        crop_enabled=bool(self.批量抠图裁剪透明边缘复选框.isChecked())
        self.批量抠图保存原结果复选框.setEnabled((not busy) and crop_enabled)
        self.批量抠图保存裁剪结果复选框.setEnabled(not busy)
        self.批量抠图保存1比1结果复选框.setEnabled(not busy)
        self.批量抠图全部保存复选框.setEnabled(not busy)
        if importing:
            self.批量抠图开始按钮.setText("导入中...")
        elif running:
            self.批量抠图开始按钮.setText("运行中...")
        else:
            self.批量抠图开始按钮.setText("开始批量抠图")
        if not busy and self.批量抠图当前状态.text().startswith("等待结果"):
            self.批量抠图当前状态.setText("运行结束")
        self.update_api_summary()

    def on_cutout_task_status(self,task_id,status):
        task_id=str(task_id or "")
        status=str(status or "")
        self.批量抠图当前状态.setText(status[:15])
        data=getattr(self,"批量抠图行索引",{}).get(task_id)
        if data is not None:
            data["status"]=status
            self._refresh_cutout_visible_row(task_id)

    def on_cutout_result_saved(self,task_id,output_path):
        task_id=str(task_id or "")
        output_path=str(output_path or "")
        target=getattr(self,"批量抠图行索引",{}).get(task_id)
        if target is None:
            target={"task_id":task_id,"origin":"","outputs":[],"status":"已保存抠图结果"}
            self.批量抠图全部行.append(target)
            self.批量抠图行索引[task_id]=target
        outputs=target.setdefault("outputs",[])
        existing_paths=[]
        for entry in outputs:
            path,_label=self._cutout_output_info(entry)
            existing_paths.append(path)
        if output_path and output_path not in existing_paths:
            path,label=self._cutout_output_info(output_path)
            outputs.append({"path":path,"label":label})
        if "完成" not in str(target.get("status","") or ""):
            target["status"]=f"已保存 {len(outputs)} 张结果图"
        self.批量抠图分页.setTotalItems(len(self.批量抠图全部行))
        if not self._refresh_cutout_visible_row(task_id):
            self.render_cutout_current_page()

    def clear_img2img_selected_folder(self,*args):
        self.图生图已选文件夹=""

    def _collect_img2img_images(self,folder):
        folder=os.path.abspath(os.path.expanduser(str(folder or "").strip().strip('"')))
        if not os.path.isdir(folder):
            return []
        exts=(".jpg",".jpeg",".png",".webp",".bmp",".tif",".tiff",".heic",".heif")
        result=[]
        for root,dirs,names in os.walk(folder):
            dirs.sort()
            for name in sorted(names):
                if name.lower().endswith(exts):
                    path=os.path.join(root,name)
                    if os.path.isfile(path):
                        result.append(os.path.abspath(path))
        return result

    def _set_img2img_folder(self,folder):
        folder=os.path.abspath(os.path.expanduser(str(folder or "").strip().strip('"')))
        if not os.path.isdir(folder):
            QMessageBox.warning(self,"文件夹无效","请选择或拖入一个有效的图片文件夹。")
            return False
        self.图生图已选文件夹=folder
        self.图生图图片输入.setText(folder)
        保存配置("img2img_folder",folder)
        self.图生图当前状态.setText("已选择图片文件夹，点击开始后分批读取")
        打印输出(f"图生图图片文件夹：{folder}")
        return True

    def select_img2img_folder(self):
        start_path=self.图生图已选文件夹 or self.图生图图片输入.text().strip() or 读取配置("img2img_folder","") or os.getcwd()
        if not os.path.isdir(start_path):
            start_path=os.getcwd()
        folder=QFileDialog.getExistingDirectory(
            self,
            "选择图生图图片文件夹",
            start_path,
            QFileDialog.ShowDirsOnly | QFileDialog.DontResolveSymlinks
        )
        if folder:
            self._set_img2img_folder(folder)

    def on_img2img_folder_dropped(self,folder):
        self._set_img2img_folder(folder)

    def _set_img2img_table_prompt_mode(self,enabled):
        """根据提示词来源切换图生图结果表的列结构。"""
        enabled=bool(enabled)
        self.图生图表格提示词模式=enabled
        if not hasattr(self,"图生图表格"):
            return
        if enabled:
            self.图生图表格.setColumnCount(4)
            self.图生图表格.setHorizontalHeaderLabels(["原图","预览图","提示词","状态"])
            self.图生图表格.horizontalHeader().setSectionResizeMode(0,QHeaderView.Fixed)
            self.图生图表格.horizontalHeader().setSectionResizeMode(1,QHeaderView.Stretch)
            self.图生图表格.horizontalHeader().setSectionResizeMode(2,QHeaderView.Stretch)
            self.图生图表格.horizontalHeader().setSectionResizeMode(3,QHeaderView.Fixed)
            self.图生图表格.setColumnWidth(0,150)
            self.图生图表格.setColumnWidth(3,190)
        else:
            self.图生图表格.setColumnCount(3)
            self.图生图表格.setHorizontalHeaderLabels(["原图","效果图","状态"])
            self.图生图表格.horizontalHeader().setSectionResizeMode(0,QHeaderView.Fixed)
            self.图生图表格.horizontalHeader().setSectionResizeMode(1,QHeaderView.Stretch)
            self.图生图表格.horizontalHeader().setSectionResizeMode(2,QHeaderView.Fixed)
            self.图生图表格.setColumnWidth(0,150)
            self.图生图表格.setColumnWidth(2,190)
        if self.图生图全部行:
            self.render_img2img_current_page()

    def on_img2img_prompt_xlsx_dropped(self,path):
        path=os.path.abspath(str(path or "").strip())
        self.图生图提示词输入.setText(path)
        保存配置("img2img_prompt",path)
        self._set_img2img_table_prompt_mode(True)
        打印输出(f"已拖入图生图提示词 Excel：{path}")

    def on_img2img_prompt_text_edited(self,text):
        path=str(text or "").strip().strip('"')
        self._set_img2img_table_prompt_mode(bool(path.lower().endswith(".xlsx") and os.path.isfile(path)))

    def _读取图生图提示词表格(self,path):
        """读取前两列：第一列图片文件名（无后缀），第二列对应提示词。"""
        try:
            from openpyxl import load_workbook
        except ImportError:
            raise Exception("缺少 openpyxl，请先执行：pip install openpyxl")
        mapping={}
        duplicate_names=[]
        wb=load_workbook(path,read_only=True,data_only=True)
        try:
            ws=wb.active
            for row_no,row in enumerate(ws.iter_rows(min_col=1,max_col=2,values_only=True),1):
                raw_name=row[0] if len(row)>0 else None
                raw_prompt=row[1] if len(row)>1 else None
                name=str(raw_name or "").strip()
                prompt=str(raw_prompt or "").strip()
                if row_no==1 and name.lower() in ("图片名称","图片名","文件名","名称") and "提示词" in prompt:
                    continue
                if not name and not prompt:
                    continue
                if not name:
                    raise ValueError(f"第 {row_no} 行图片名称为空")
                if not prompt:
                    raise ValueError(f"第 {row_no} 行提示词为空")
                # 即使用户误填了后缀或路径，也统一归一化为不含路径和后缀的文件名。
                normalized=os.path.splitext(os.path.basename(name.replace('\\','/')))[0].strip()
                if not normalized:
                    raise ValueError(f"第 {row_no} 行图片名称无效")
                key=normalized.casefold()
                if key in mapping:
                    duplicate_names.append(normalized)
                mapping[key]=prompt
        finally:
            wb.close()
        if not mapping:
            raise ValueError("Excel 中没有可用数据；第一列应为图片名称，第二列应为提示词。")
        if duplicate_names:
            打印输出(f"提示词 Excel 存在重复图片名称，将使用最后一条提示词：{', '.join(duplicate_names[:10])}")
        return mapping

    def _读取图生图输入图片(self):
        folder=self.图生图已选文件夹 or self.图生图图片输入.text().strip().strip('"')
        if not folder or not os.path.isdir(folder):
            return []
        folder=os.path.abspath(folder)
        self.图生图已选文件夹=folder
        保存配置("img2img_folder",folder)
        return self._collect_img2img_images(folder)

    def kaishhitushengtu(self):
        if bool(getattr(self,"图生图导入中",False)):
            打印输出("提示：图生图正在分批导入图片。")
            return
        if getattr(self,"图生图管理器",None) and self.图生图管理器.是否运行中():
            打印输出("提示：图生图正在运行。")
            return

        auto_prompt=bool(self.图生图AI自动生成提示词.isChecked())
        auto_prompt_key=self.图生图AI自动生成提示词输入.text().strip()
        prompt_input=self.图生图提示词输入.text().strip().strip('"')
        if auto_prompt and not auto_prompt_key:
            QMessageBox.warning(self,"AI提示词密钥为空","请先填写AI自动生成提示词密钥。")
            return
        if not auto_prompt and not prompt_input:
            QMessageBox.warning(self,"提示词为空","请先输入图生图提示词。")
            return

        xlsx_mode=(not auto_prompt) and prompt_input.lower().endswith(".xlsx")
        prompt_mapping={}
        prompt="" if auto_prompt else prompt_input
        if xlsx_mode:
            xlsx_path=os.path.abspath(os.path.expanduser(prompt_input))
            if not os.path.isfile(xlsx_path):
                QMessageBox.warning(self,"表格不存在","提示词输入框中的 .xlsx 文件不存在。")
                return
            try:
                prompt_mapping=self._读取图生图提示词表格(xlsx_path)
            except Exception as e:
                QMessageBox.warning(self,"提示词表格读取失败",str(e))
                return
            prompt=""

        folder=self.图生图已选文件夹 or self.图生图图片输入.text().strip().strip('"')
        folder=os.path.abspath(os.path.expanduser(folder)) if folder else ""
        if not folder or not os.path.isdir(folder):
            QMessageBox.warning(self,"没有图片","请先选择或拖入有效的图片文件夹。")
            return

        API管理器.refresh_from_db()
        if API管理器.get_enabled_count()<=0:
            QMessageBox.warning(self,"没有可用API Key","请先打开 API Key配置，添加并启用 Key，然后刷新余额。")
            return

        amount=int(self.图生图生成数量.value())
        保存配置("img2img_prompt",prompt_input)
        保存配置("img2img_amount",amount)
        保存配置("img2img_folder",folder)
        保存配置("img2img_auto_prompt_enabled","1" if auto_prompt else "0")
        保存配置("img2img_auto_prompt_key",auto_prompt_key)

        self.图生图导入令牌=str(time.time_ns())
        self.图生图导入提示词=prompt
        self.图生图提示词映射=prompt_mapping
        self._set_img2img_table_prompt_mode(xlsx_mode)
        self.图生图导入生成数量=amount
        self.图生图待启动任务=[]
        self.图生图全部行=[]
        self.图生图当前页行=[]
        self.图生图行索引={}
        self.图生图导入停止事件.clear()
        self.图生图导入中=True

        self.图生图分页.current_page=1
        self.图生图分页.setTotalItems(0)
        self.图生图表格.setRowCount(0)
        self.图生图进度.setValueSmoothly(0,100)
        self.图生图任务统计.setText("总任务：0  |  已完成：0  |  成功：0  |  失败：0  |  已保存效果图：0")
        self.图生图当前状态.setText("正在分批读取图片...")
        self.on_img2img_running_changed(False)

        if auto_prompt:
            打印输出(f"开始分批读取图生图文件夹：{folder}（AI自动生成提示词）")
        elif xlsx_mode:
            打印输出(f"开始按提示词 Excel 匹配图生图文件：{folder}（表格提示词 {len(prompt_mapping)} 条）")
        else:
            打印输出(f"开始分批读取图生图文件夹：{folder}")
        threading.Thread(
            target=self._scan_img2img_folder_in_batches,
            args=(folder,self.图生图导入令牌),
            name="图生图图片分批导入线程",
            daemon=True
        ).start()

    def _scan_img2img_folder_in_batches(self,folder,run_token,batch_size=12):
        """后台扫描文件夹，每批发送少量图片给主线程，避免一次性写表卡顿。"""
        exts=(".jpg",".jpeg",".png",".webp",".bmp",".tif",".tiff",".heic",".heif")
        batch=[]
        total=0
        skipped=0
        error=""
        try:
            for root,dirs,names in os.walk(folder):
                if self.图生图导入停止事件.is_set():
                    break
                dirs.sort()
                for name in sorted(names):
                    if self.图生图导入停止事件.is_set():
                        break
                    if not name.lower().endswith(exts):
                        continue
                    path=os.path.join(root,name)
                    if not os.path.isfile(path):
                        continue
                    prompt=""
                    if self.图生图表格提示词模式:
                        image_name=os.path.splitext(os.path.basename(name))[0].strip().casefold()
                        prompt=str(self.图生图提示词映射.get(image_name,"") or "").strip()
                        if not prompt:
                            skipped+=1
                            continue
                    total+=1
                    batch.append({
                        "task_id":f"img2img-{run_token}-{total}",
                        "origin":os.path.abspath(path),
                        "prompt":prompt
                    })
                    if len(batch)>=batch_size:
                        print_signal.img2img_import_batch.emit({
                            "token":run_token,
                            "items":batch
                        })
                        batch=[]
                        time.sleep(0.015)
            if batch:
                print_signal.img2img_import_batch.emit({
                    "token":run_token,
                    "items":batch
                })
        except Exception as e:
            error=str(e)

        print_signal.img2img_import_finished.emit({
            "token":run_token,
            "total":total,
            "skipped":skipped,
            "stopped":self.图生图导入停止事件.is_set(),
            "error":error
        })

    def _append_img2img_import_rows(self,old_total,new_total):
        """只把本批落在当前页范围内的行写入表格。"""
        if new_total<=old_total:
            return
        page=self.图生图分页.getCurrentPage()
        page_size=self.图生图分页.getPageSize()
        start=(page-1)*page_size
        end=start+page_size
        add_start=max(old_total,start)
        add_end=min(new_total,end)
        if add_start>=add_end:
            self.图生图当前页行=self.图生图全部行[start:min(new_total,end)]
            return

        visible_count=max(0,min(new_total,end)-start)
        if self.图生图表格.rowCount()<visible_count:
            self.图生图表格.setRowCount(visible_count)

        self.图生图表格.setUpdatesEnabled(False)
        try:
            for global_index in range(add_start,add_end):
                row=global_index-start
                data=self.图生图全部行[global_index]
                self.图生图表格.setRowHeight(row,86)
                self.图生图表格.setCellWidget(row,0,self.make_img2img_thumbnail_widget(data.get("origin",""),"原图"))
                self.图生图表格.setCellWidget(row,1,self.make_img2img_outputs_widget(data.get("outputs",[])))
                status_col=2
                if self.图生图表格提示词模式:
                    prompt_item=QTableWidgetItem(str(data.get("prompt","") or ""))
                    prompt_item.setToolTip(str(data.get("prompt","") or ""))
                    self.图生图表格.setItem(row,2,prompt_item)
                    status_col=3
                self.图生图表格.setItem(row,status_col,self.make_status_item(str(data.get("status","等待中") or "等待中")))
        finally:
            self.图生图表格.setUpdatesEnabled(True)
            self.图生图表格.viewport().update()
        self.图生图当前页行=self.图生图全部行[start:min(new_total,end)]

    def on_img2img_import_batch(self,payload):
        try:
            payload=dict(payload or {})
            if str(payload.get("token",""))!=str(getattr(self,"图生图导入令牌","")):
                return
            if not bool(getattr(self,"图生图导入中",False)):
                return
            items=list(payload.get("items") or [])
            if not items:
                return

            old_total=len(self.图生图全部行)
            for item in items:
                task_id=str(item.get("task_id","") or "")
                origin=str(item.get("origin","") or "")
                if not task_id or not origin:
                    continue
                prompt=str(item.get("prompt","") or "").strip()
                task={"task_id":task_id,"origin":origin,"prompt":prompt}
                self.图生图待启动任务.append(task)
                row_data={
                    "task_id":task_id,
                    "origin":origin,
                    "prompt":prompt,
                    "outputs":[],
                    "status":"等待分配 API"
                }
                self.图生图全部行.append(row_data)
                self.图生图行索引[task_id]=row_data

            new_total=len(self.图生图全部行)
            self.图生图分页.setTotalItems(new_total)
            self._append_img2img_import_rows(old_total,new_total)
            self.图生图当前状态.setText(f"分批导入中：已读取 {new_total} 张")
            self.图生图任务统计.setText(
                f"总任务：{new_total}  |  已完成：0  |  成功：0  |  失败：0  |  已保存效果图：0"
            )
        except Exception as e:
            打印输出(f"图生图分批写入表格失败：{e}")

    def on_img2img_import_finished(self,payload):
        payload=dict(payload or {})
        if str(payload.get("token",""))!=str(getattr(self,"图生图导入令牌","")):
            return

        self.图生图导入中=False
        total=len(self.图生图待启动任务)
        stopped=bool(payload.get("stopped",False))
        error=str(payload.get("error","") or "")
        skipped=int(payload.get("skipped",0) or 0)

        if stopped:
            self.图生图当前状态.setText(f"已停止导入，共读取 {total} 张")
            打印输出(f"图生图图片导入已停止：已分批读取 {total} 张，未开始 API 任务")
            self.on_img2img_running_changed(False)
            return

        if error:
            self.图生图当前状态.setText("导入失败")
            QMessageBox.warning(self,"图生图导入失败",error)
            打印输出(f"图生图图片分批导入失败：{error}")
            self.on_img2img_running_changed(False)
            return

        if total<=0:
            self.图生图当前状态.setText("没有匹配的图片")
            message="所选文件夹及子文件夹内没有支持的图片格式。"
            if self.图生图表格提示词模式:
                message="没有图片文件名与 Excel 第一列匹配，请检查名称是否完全一致（无需后缀）。"
            QMessageBox.warning(self,"没有图片",message)
            self.on_img2img_running_changed(False)
            return

        prompt=self.图生图导入提示词
        amount=self.图生图导入生成数量
        self.图生图当前状态.setText(f"导入完成：{total} 张，准备分配 API")
        skipped_text=f"，跳过未匹配图片 {skipped} 张" if self.图生图表格提示词模式 else ""
        打印输出(f"图生图图片分批导入完成：共 {total} 张{skipped_text}，开始分配 API")
        auto_prompt=bool(self.图生图AI自动生成提示词.isChecked())
        auto_prompt_key=self.图生图AI自动生成提示词输入.text().strip()
        ok,msg=self.图生图管理器.启动(list(self.图生图待启动任务),prompt,amount,auto_prompt,auto_prompt_key)
        if not ok:
            QMessageBox.warning(self,"无法开始图生图",msg)
            打印输出(f"图生图无法开始：{msg}")
            self.on_img2img_running_changed(False)

    def open_img2img_auto_prompt_template_dialog(self):
        dialog=QDialog(self)
        dialog.setWindowTitle("生成提示词")
        dialog.resize(720,420)
        root=QVBoxLayout(dialog)
        root.setContentsMargins(14,14,14,14)
        root.setSpacing(10)

        editor=QTextEdit(dialog)
        editor.setAcceptRichText(False)
        editor.setLineWrapMode(QTextEdit.WidgetWidth)
        editor.setPlainText(读取配置("img2img_auto_prompt_template",默认图生图AI提示词模板) or 默认图生图AI提示词模板)
        root.addWidget(editor,1)

        buttons = QHBoxLayout()

        # 1. 先把"前往官网界面"加到最左边
        dkkimigw = QPushButton("前往官网界面", dialog)
        buttons.addWidget(dkkimigw)

        buttons.addStretch(1)
        ok_btn = QPushButton("确定", dialog)
        cancel_btn = QPushButton("取消", dialog)
        buttons.addWidget(ok_btn)
        buttons.addWidget(cancel_btn)
        root.addLayout(buttons)
        def save_and_close():
            保存配置("img2img_auto_prompt_template",editor.toPlainText())
            dialog.accept()

        def kimiqwgwjm():
            try:
                QDesktopServices.openUrl(QUrl("https://console.volcengine.com/ark/region:cn-beijing/apiKey"))
            except Exception as e:
                QMessageBox.warning(self, "打开失败", f"无法打开网站：{e}")
        dkkimigw.clicked.connect(kimiqwgwjm)
        ok_btn.clicked.connect(save_and_close)
        cancel_btn.clicked.connect(dialog.reject)
        dialog.exec_()

    def tingzhitushengtu(self):
        """停止图生图导入或停止继续分配图生图任务。"""
        if bool(getattr(self,"图生图导入中",False)):
            self.图生图导入停止事件.set()
            self.图生图停止按钮.setEnabled(False)
            self.图生图当前状态.setText("正在停止图片导入...")
            打印输出("正在停止图生图图片分批导入...")
            return

        if getattr(self,"图生图管理器",None) and self.图生图管理器.是否运行中():
            ok,msg=self.图生图管理器.停止()
            if ok:
                self.图生图停止按钮.setEnabled(False)
                self.图生图当前状态.setText("已停止继续分配，运行中的任务正在收尾")
                for data in self.图生图全部行:
                    status=str(data.get("status","") or "")
                    if status in ("等待分配 API","等待中") or status.startswith("提交图生图任务"):
                        data["status"]="已停止"
                self.render_img2img_current_page()
            else:
                打印输出(f"图生图停止失败：{msg}")
            return

        打印输出("提示：图生图当前没有运行。")

    def _load_img2img_preview_pixmap(self,path,size=72):
        """读取图生图缩略图；QPixmap 失败时使用 Pillow 转为内存 PNG。"""
        path=str(path or "")
        if not path or not os.path.isfile(path):
            return QPixmap()
        pix=QPixmap(path)
        if pix.isNull():
            try:
                with Image.open(path) as image:
                    image.seek(0)
                    if image.mode not in ("RGB","RGBA"):
                        image=image.convert("RGBA")
                    memory=io.BytesIO()
                    image.save(memory,format="PNG")
                    pix.loadFromData(memory.getvalue(),"PNG")
            except Exception:
                return QPixmap()
        if not pix.isNull():
            pix=pix.scaled(size,size,Qt.KeepAspectRatio,Qt.SmoothTransformation)
        return pix

    def make_img2img_thumbnail_widget(self,path,title="原图"):
        """创建居中的图生图缩略图；鼠标经过时显示共用大图预览。"""
        path=str(path or "")
        container=QWidget(self.图生图表格)
        layout=QHBoxLayout(container)
        layout.setContentsMargins(6,3,6,3)
        layout.setSpacing(0)
        layout.addStretch(1)
        preview=HoverImageLabel(
            path,
            self.preview,
            container,
            size=72,
            tooltip_text=f"{title}\n{path}" if path else title
        )
        pix=self._load_img2img_preview_pixmap(path,68)
        if not pix.isNull():
            preview.setPixmap(pix)
        else:
            preview.setCursor(Qt.ArrowCursor)
            preview.setText("预览失败")
        layout.addWidget(preview,0,Qt.AlignCenter)
        layout.addStretch(1)
        return container

    def make_img2img_outputs_widget(self,paths):
        """同一任务的全部效果图横向显示；每张图均支持鼠标悬停大图预览。"""
        paths=[str(path) for path in list(paths or []) if path and os.path.isfile(str(path))]
        scroll=QScrollArea(self.图生图表格)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        scroll.setStyleSheet("QScrollArea{background:transparent;border:none;} QScrollArea>QWidget>QWidget{background:transparent;}")

        content=QWidget()
        row_layout=QHBoxLayout(content)
        row_layout.setContentsMargins(6,3,6,3)
        row_layout.setSpacing(8)
        for index,path in enumerate(paths,1):
            preview=HoverImageLabel(
                path,
                self.preview,
                content,
                size=72,
                tooltip_text=f"效果图 {index}\n{path}"
            )
            pix=self._load_img2img_preview_pixmap(path,68)
            if not pix.isNull():
                preview.setPixmap(pix)
            else:
                preview.setCursor(Qt.ArrowCursor)
                preview.setText("预览失败")
            row_layout.addWidget(preview,0,Qt.AlignVCenter)
        if not paths:
            empty=QLabel("等待效果图")
            empty.setAlignment(Qt.AlignCenter)
            empty.setStyleSheet("color:#94A3B8;font-weight:700;")
            row_layout.addWidget(empty)
        row_layout.addStretch(1)
        content.setMinimumWidth(max(120,len(paths)*80+16))
        scroll.setWidget(content)
        return scroll

    def _refresh_img2img_visible_row(self,task_id,refresh_outputs=False):
        """只刷新当前页中指定任务的一行，避免状态频繁变化时整表闪烁。"""
        task_id=str(task_id or "")
        for row,data in enumerate(getattr(self,"图生图当前页行",[]) or []):
            if str(data.get("task_id","") or "")==task_id:
                if refresh_outputs:
                    self.图生图表格.setCellWidget(row,1,self.make_img2img_outputs_widget(data.get("outputs",[])))
                status_col=3 if self.图生图表格提示词模式 else 2
                self.图生图表格.setItem(row,status_col,self.make_status_item(str(data.get("status","等待中") or "等待中")))
                self.图生图表格.viewport().update()
                return True
        return False

    def render_img2img_current_page(self):
        if not hasattr(self,"图生图表格"):
            return
        total=len(self.图生图全部行)
        if self.图生图分页.total_items!=total:
            self.图生图分页.setTotalItems(total)
        page=self.图生图分页.getCurrentPage()
        size=self.图生图分页.getPageSize()
        start=(page-1)*size
        rows=self.图生图全部行[start:start+size]
        self.图生图当前页行=rows
        self._img2img_render_token=int(getattr(self,"_img2img_render_token",0) or 0)+1
        token=self._img2img_render_token
        self.图生图表格.setUpdatesEnabled(False)
        try:
            self.图生图表格.setRowCount(0)
            self.图生图表格.setRowCount(len(rows))
        finally:
            self.图生图表格.setUpdatesEnabled(True)
            self.图生图表格.viewport().update()
        self._render_img2img_page_batch(token,0)

    def _render_img2img_page_batch(self,token,start_row,batch_size=12):
        if token!=getattr(self,"_img2img_render_token",None):
            return
        rows=list(getattr(self,"图生图当前页行",[]) or [])
        if start_row>=len(rows):
            self.图生图表格.viewport().update()
            return
        end_row=min(len(rows),start_row+batch_size)
        self.图生图表格.setUpdatesEnabled(False)
        try:
            for row in range(start_row,end_row):
                data=rows[row]
                self.图生图表格.setRowHeight(row,86)
                self.图生图表格.setCellWidget(row,0,self.make_img2img_thumbnail_widget(data.get("origin",""),"原图"))
                self.图生图表格.setCellWidget(row,1,self.make_img2img_outputs_widget(data.get("outputs",[])))
                status_col=2
                if self.图生图表格提示词模式:
                    prompt_item=QTableWidgetItem(str(data.get("prompt","") or ""))
                    prompt_item.setToolTip(str(data.get("prompt","") or ""))
                    self.图生图表格.setItem(row,2,prompt_item)
                    status_col=3
                self.图生图表格.setItem(row,status_col,self.make_status_item(str(data.get("status","等待中") or "等待中")))
        finally:
            self.图生图表格.setUpdatesEnabled(True)
            self.图生图表格.viewport().update()
        QTimer.singleShot(1,lambda:self._render_img2img_page_batch(token,end_row,batch_size))

    def tustshujbianhuha(self,size):
        self.图生图分页.current_page=1
        self.render_img2img_current_page()

    def update_img2img_progress(self,value):
        self.图生图进度.setValueSmoothly(float(value),150)

    def update_img2img_stats(self,total,done,success,failed,saved):
        self.图生图任务统计.setText(
            f"总任务：{total}  |  已完成：{done}  |  成功：{success}  |  失败：{failed}  |  已保存效果图：{saved}"
        )
        self.update_api_summary()

    def on_img2img_running_changed(self,running):
        running=bool(running)
        importing=bool(getattr(self,"图生图导入中",False))
        busy=running or importing
        self.图生图开始按钮.setEnabled(not busy)
        self.图生图停止按钮.setEnabled(busy)
        self.图生图选择图片按钮.setEnabled(not busy)
        self.图生图图片输入.setEnabled(not busy)
        auto_prompt=bool(self.图生图AI自动生成提示词.isChecked()) if hasattr(self,"图生图AI自动生成提示词") else False
        self.图生图提示词输入.setEnabled((not busy) and (not auto_prompt))
        if hasattr(self,"图生图AI自动生成提示词"):
            self.图生图AI自动生成提示词.setEnabled(not busy)
        if hasattr(self,"图生图AI自动生成提示词输入"):
            self.图生图AI自动生成提示词输入.setEnabled(not busy)
        if hasattr(self,"图生图AI提示词模板按钮"):
            self.图生图AI提示词模板按钮.setEnabled(not busy)
        self.图生图生成数量.setEnabled(not busy)
        if importing:
            self.图生图开始按钮.setText("导入中...")
        elif running:
            self.图生图开始按钮.setText("运行中...")
        else:
            self.图生图开始按钮.setText("开始图生图")
        if not busy and self.图生图当前状态.text().startswith("等待结果"):
            self.图生图当前状态.setText("运行结束")
        self.update_api_summary()

    def on_img2img_task_status(self,task_id,status):
        task_id=str(task_id or "")
        status=str(status or "")
        self.图生图当前状态.setText(status[:15])
        data=getattr(self,"图生图行索引",{}).get(task_id)
        if data is not None:
            data["status"]=status
            self._refresh_img2img_visible_row(task_id,refresh_outputs=False)

    def schedule_img2img_output_refresh(self,task_id):
        task_id=str(task_id or "")
        if not task_id:
            return
        self._img2img_output_refresh_pending.add(task_id)
        if not self.img2img_output_refresh_timer.isActive():
            self.img2img_output_refresh_timer.start(150)

    def flush_img2img_output_refresh(self):
        pending=list(getattr(self,"_img2img_output_refresh_pending",set()) or [])
        self._img2img_output_refresh_pending.clear()
        if not pending:
            return
        visible_ids={
            str(data.get("task_id","") or "")
            for data in (getattr(self,"图生图当前页行",[]) or [])
        }
        for task_id in pending:
            if task_id in visible_ids:
                self._refresh_img2img_visible_row(task_id,refresh_outputs=True)

    def on_img2img_result_saved(self,task_id,output_path):
        task_id=str(task_id or "")
        output_path=str(output_path or "")
        target=getattr(self,"图生图行索引",{}).get(task_id)
        if target is None:
            target={"task_id":task_id,"origin":"","prompt":"","outputs":[],"status":"已保存效果图"}
            self.图生图全部行.append(target)
            self.图生图行索引[task_id]=target
        outputs=target.setdefault("outputs",[])
        if output_path and output_path not in outputs:
            outputs.append(output_path)
        if "完成" not in str(target.get("status","") or ""):
            target["status"]=f"已保存 {len(outputs)} 张效果图"
        self.图生图分页.setTotalItems(len(self.图生图全部行))
        self.schedule_img2img_output_refresh(task_id)

    def on_textgen_xlsx_dropped(self,path):
        path=os.path.abspath(str(path or "").strip())
        if not os.path.isfile(path) or not path.lower().endswith(".xlsx"):
            QMessageBox.warning(self,"文件无效","请拖入有效的 .xlsx 文件。")
            return
        self.文生图表格输入.setText(path)
        保存配置("textgen_xlsx_path",path)
        打印输出(f"已拖入文生图 Excel：{path}")

    def xzwstbg(self):
        start_path=self.文生图表格输入.text().strip() or os.getcwd()
        path,_=QFileDialog.getOpenFileName(self,"选择文生图 Excel",start_path,"Excel文件 (*.xlsx)")
        if path:
            self.文生图表格输入.setText(path)
            保存配置("textgen_xlsx_path",path)

    def kswstyx(self):
        if getattr(self,"文生图管理器",None) and self.文生图管理器.是否运行中():
            打印输出("提示:文生图正在运行。")
            return
        path=self.文生图表格输入.text().strip()
        if not path:
            打印输出("提示:请先选择 .xlsx 文件。")
            return
        if not os.path.isfile(path) or not path.lower().endswith(".xlsx"):
            打印输出("提示:请选择有效的 .xlsx 文件。")
            return
        API管理器.refresh_from_db()
        if API管理器.get_enabled_count()<=0:
            QMessageBox.warning(self,"没有可用API Key","请先打开 API Key配置，添加并启用 Key，然后刷新余额。")
            return
        保存配置("textgen_xlsx_path",path)
        self.文生图开始按钮.setEnabled(False)
        self.文生图开始按钮.setText("读取表格中...")
        self.文生图浏览按钮.setEnabled(False)
        self.文生图进度.setValueSmoothly(0,100)
        打印输出(f"正在读取文生图表格：{path}")
        def worker(filename):
            try:
                tasks=self._解析文生图Excel(filename)
                print_signal.textgen_file_loaded.emit(tasks,"")
            except Exception as e:
                print_signal.textgen_file_loaded.emit([],str(e))
        threading.Thread(target=worker,args=(path,),name="读取文生图Excel",daemon=True).start()

    def _解析文生图Excel(self,path):
        try:
            from openpyxl import load_workbook
        except Exception:
            raise Exception("缺少 openpyxl，请先执行：pip install openpyxl")
        wb=None
        try:
            wb=load_workbook(path,read_only=True,data_only=True)
            ws=wb.active
            tasks=[]
            errors=[]
            first_nonempty=True
            header_words=('图片高度', '图片宽度', '图片数量', '风格描述', '提示词')

            def is_blank(v):
                return v is None or str(v).strip()==""

            def to_int(v,name,row_no):
                try:
                    value=int(float(str(v).strip()))
                except:
                    raise ValueError(f"第 {row_no} 行{name}不是有效整数：{v}")
                if value<=0:
                    raise ValueError(f"第 {row_no} 行{name}必须大于0：{value}")
                return value

            for row_no,values in enumerate(ws.iter_rows(min_col=1,max_col=5,values_only=True),1):
                vals=list(values or (None,None,None,None,None))
                if all(is_blank(v) for v in vals):
                    continue
                joined=" ".join(str(v or "").strip().lower() for v in vals)
                if first_nonempty:
                    first_nonempty=False
                    # 支持“图片高度/图片宽度/图片数量/风格描述/提示词”表头。
                    if any(word.lower() in joined for word in header_words):
                        try:
                            float(str(vals[0]).strip()); float(str(vals[1]).strip()); float(str(vals[2]).strip())
                        except:
                            continue
                try:
                    height=to_int(vals[0],"图片高度",row_no)
                    width=to_int(vals[1],"图片宽度",row_no)
                    batch_size=to_int(vals[2],"图片数量",row_no)
                    style="" if vals[3] is None else str(vals[3]).strip()
                    prompt="" if vals[4] is None else str(vals[4]).strip()
                    if not prompt:
                        raise ValueError(f"第 {row_no} 行提示词为空")
                    tasks.append({
                        "excel_row":row_no,
                        "height":height,
                        "width":width,
                        "batch_size":batch_size,
                        "style":style,
                        "prompt":prompt
                    })
                except Exception as e:
                    errors.append(str(e))
                    if len(errors)>=20:
                        break
            if errors:
                extra="\n".join(errors)
                raise Exception(f"Excel数据格式有误：\n{extra}")
            if not tasks:
                raise Exception("Excel中没有可执行的数据。列顺序必须是：高度、宽度、数量、风格描述、提示词。")
            return tasks
        finally:
            try:
                if wb is not None:
                    wb.close()
            except:
                pass

    def on_textgen_file_loaded(self,tasks,error):
        self.文生图浏览按钮.setEnabled(True)
        self.文生图开始按钮.setText("开始文生图")
        if error:
            self.文生图开始按钮.setEnabled(True)
            QMessageBox.warning(self,"读取Excel失败",error)
            打印输出(f"读取文生图Excel失败：{error}")
            return
        ok,msg=self.文生图管理器.启动(tasks)
        if not ok:
            self.文生图开始按钮.setEnabled(True)
            QMessageBox.warning(self,"无法开始",msg)
            打印输出(f"文生图无法开始：{msg}")

    def tzwstyx(self):
        ok,msg=self.文生图管理器.停止()
        if not ok:
            QMessageBox.information(self,"提示",msg)

    def update_textgen_progress(self,value):
        self.文生图进度.setValueSmoothly(float(value),150)

    def update_textgen_stats(self,total,done,success,failed,saved):
        self.文生图任务统计.setText(
            f"总任务：{total}  |  已完成：{done}  |  成功：{success}  |  失败：{failed}  |  已保存图片：{saved}"
        )
        self.update_api_summary()

    def on_textgen_running_changed(self,running):
        running=bool(running)
        self.文生图开始按钮.setEnabled(not running)
        self.文生图停止按钮.setEnabled(running)
        self.文生图浏览按钮.setEnabled(not running)
        self.文生图表格输入.setEnabled(not running)
        self.文生图开始按钮.setText("运行中..." if running else "开始文生图")
        self.update_api_summary()

    def get_local_download_count(self):
        """统计已经下载到本地完成目录的图片数量。"""
        folder=os.path.join(os.getcwd(),"图片下载")
        if not os.path.exists(folder):
            return 0
        exts=(".jpg",".jpeg",".png",".webp",".bmp")
        try:
            return len([f for f in os.listdir(folder) if f.lower().endswith(exts)])
        except:
            return 0

    def import_local_images(self):
        """从本地文件夹导入图片，直接进入AI待提取队列。"""
        try:
            folder=QFileDialog.getExistingDirectory(self,"选择本地图片文件夹",os.getcwd())
            if not folder:
                return
            exts=(".jpg",".jpeg",".png",".webp",".bmp",".heic",".heif")
            files=[]
            for root,dirs,names in os.walk(folder):
                for name in names:
                    if name.lower().endswith(exts):
                        files.append(os.path.join(root,name))
            if not files:
                QMessageBox.information(self,"提示","该文件夹没有找到支持的图片。")
                return
            if 图片接收器实例 is None:
                QMessageBox.warning(self,"提示","图片接收器还没有启动，请稍后再试。")
                return
            new_items=[]
            added=0
            with 图片接收器实例.queue_lock:
                for idx,path in enumerate(files):
                    url="local://"+os.path.abspath(path).replace("\\","/")
                    info={
                        "url":url,
                        "file":path,
                        "origin":path,
                        "title":os.path.basename(path),
                        "productId":os.path.splitext(os.path.basename(path))[0],
                        "price":"",
                        "sales":0,
                        "isHot":False,
                        "_queueSeq":图片接收器实例.分配队列序号()
                    }
                    new_items.append(info)
                    图片接收器实例.total_tasks+=1
                    added+=1
            if new_items:
                print_signal.batch_received.emit(new_items)
                for info in new_items:
                    print_signal.task_started.emit(info["url"],info["file"])
                    图片接收器实例.按队列顺序加入AI队列(info)
                图片接收器实例._更新进度()
                打印输出(f"已导入本地图片：{added} 张，已加入AI待提取队列")
                QMessageBox.information(self,"导入完成",f"已导入 {added} 张本地图片。")
            else:
                QMessageBox.information(self,"提示","没有新增图片，可能已经导入过。")
            try:
                self.floating_icon.update()
            except:
                pass
        except Exception as e:
            QMessageBox.warning(self,"导入失败",str(e))

    def start_download_decode_copy(self):
        """后台读取网页上的加密文本，解密后复制到剪切板，避免卡住界面。"""
        self.复制插件代码按钮.setEnabled(False)
        self.复制插件代码按钮.setText("读取中...")
        threading.Thread(target=self._download_decode_copy_worker,daemon=True).start()

    def _download_decode_copy_worker(self):
        try:
            url="https://python-daima.oss-cn-beijing.aliyuncs.com/%E5%9B%BE%E7%89%87%E9%80%89%E6%8B%A9-%E7%BD%91%E9%A1%B5%E4%B8%8A%E7%9A%84%E6%B2%B9%E7%8C%B4%E6%8F%92%E4%BB%B6%E4%BB%A3%E7%A0%81.txt"
            response=requests.get(url,timeout=30)
            response.raise_for_status()
            code=response.content.decode('utf-8',errors='ignore')
            code=re.sub(r'[\x00-\x08\x0B\x0C\x0E-\x1F\x7F\u200B-\u200F\u202A-\u202E]','',code)
            step4_decoded=base64.b64decode(code.encode())
            step3=zlib.decompress(step4_decoded).decode()
            step2=base64.b64decode(step3.encode()).decode()
            step1=''.join(chr(ord(c)-ord("xiao"[i % len("xiao")])) for i,c in enumerate(step2))
            original_content=base64.b64decode(step1.encode()).decode()
            print_signal.decode_copy_done.emit(True,original_content)
        except Exception as e:
            print_signal.decode_copy_done.emit(False,str(e))

    def on_decode_copy_done(self,ok,text):
        self.复制插件代码按钮.setEnabled(True)
        self.复制插件代码按钮.setText("读取并复制插件")
        if ok:
            QApplication.clipboard().setText(text)
            QMessageBox.information(self,"成功",f"插件代码已复制到剪切板，\n 对应浏览器下载脚本猫或者油猴插件搭配使用\n共 {len(text)} 个字符。")
            打印输出(f"插件代码已读取并复制到剪切板：，\n 对应浏览器下载脚本猫或者油猴插件搭配使用\n共 {len(text)} 个字符。")
        else:
            QMessageBox.warning(self,"读取失败",text)
            打印输出(f"插件代码读取失败：{text}")

    def save_extract_object(self, text):
        global 提取对象名称
        提取对象名称=(text or "Product").strip() or "Product"
        保存配置("extract_object", 提取对象名称)

    def open_api_config(self):
        dlg=APIKeyConfigDialog(self)
        dlg.exec_()
        API管理器.refresh_from_db()
        self.update_api_summary()

    def update_api_summary(self):
        total=API管理器.get_total_balance()
        enabled=API管理器.get_enabled_count()
        con=API管理器.get_total_concurrency()
        running=API管理器.get_running_count()
        self.余额标签.setText(f"总余额：{total} RH币 | 可用Key：{enabled} | 运行：{running}/{con}")
        self.setWindowTitle(f"谷歌图片下载接收器   当前可用总并发 【{con}】  运行中【{running}】")
        try:
            if hasattr(self,"floating_icon"):
                self.floating_icon.update()
        except:
            pass

    def refresh_balance_async(self):
        API管理器.refresh_balances_async()
        QTimer.singleShot(600,self.update_api_summary)
        QTimer.singleShot(1800,self.update_api_summary)

    def _balance_worker(self,key):
        API管理器.refresh_balances()
        self.update_api_summary()

    def update_balance_label(self, remain):
        self.update_api_summary()

    def modern_style(self):
        return """
        QWidget#Root{background:#EEF2F7;color:#172033;font-family:"Microsoft YaHei UI","Segoe UI",sans-serif;font-size:13px;}
        QFrame#Card{background:#FFFFFF;border:1px solid #E2E8F0;border-radius:18px;}
        QLabel#Title{font-size:20px;font-weight:900;color:#0F172A;}
        QLabel#TitleSmall{font-size:14px;font-weight:800;color:#0F172A;}
        QLabel#SubText{color:#64748B;font-weight:700;}
        QLabel#BalanceLabel{background:#ECFDF5;color:#047857;border:1px solid #A7F3D0;border-radius:10px;padding:7px 10px;font-weight:900;}
        QLineEdit{background:#F8FAFC;border:1px solid #CBD5E1;border-radius:10px;padding:7px 10px;min-width:92px;color:#0F172A;}
        QLineEdit:focus{border:1px solid #38BDF8;background:#FFFFFF;}
        QSpinBox#Img2ImgAmountSpin{
            background:#F8FAFC;
            color:#0F172A;
            border:1px solid #CBD5E1;
            border-radius:10px;
            padding:6px 28px 6px 10px;
            font-weight:900;
            selection-background-color:#DBEAFE;
            selection-color:#1E3A8A;
        }
        QSpinBox#Img2ImgAmountSpin:hover{
            background:#FFFFFF;
            border:1px solid #60A5FA;
        }
        QSpinBox#Img2ImgAmountSpin:focus{
            background:#FFFFFF;
            border:1px solid #38BDF8;
        }
        QSpinBox#Img2ImgAmountSpin:disabled{
            background:#F1F5F9;
            color:#94A3B8;
            border-color:#E2E8F0;
        }
        QSpinBox#Img2ImgAmountSpin::up-button{
            subcontrol-origin:border;
            subcontrol-position:top right;
            width:25px;
            background:#F1F5F9;
            border:none;
            border-left:1px solid #E2E8F0;
            border-bottom:1px solid #E2E8F0;
            border-top-right-radius:9px;
        }
        QSpinBox#Img2ImgAmountSpin::down-button{
            subcontrol-origin:border;
            subcontrol-position:bottom right;
            width:25px;
            background:#F1F5F9;
            border:none;
            border-left:1px solid #E2E8F0;
            border-bottom-right-radius:9px;
        }
        QSpinBox#Img2ImgAmountSpin::up-button:hover,
        QSpinBox#Img2ImgAmountSpin::down-button:hover{
            background:#DBEAFE;
        }
        QSpinBox#Img2ImgAmountSpin::up-arrow{
            image:none;
            width:0px;
            height:0px;
            border-left:4px solid transparent;
            border-right:4px solid transparent;
            border-bottom:5px solid #475569;
        }
        QSpinBox#Img2ImgAmountSpin::down-arrow{
            image:none;
            width:0px;
            height:0px;
            border-left:4px solid transparent;
            border-right:4px solid transparent;
            border-top:5px solid #475569;
        }
        QCheckBox#CutoutOptionCheck{
            color:#334155;
            background:#F8FAFC;
            border:1px solid #CBD5E1;
            border-radius:10px;
            padding:7px 10px 7px 8px;
            font-weight:900;
            spacing:7px;
        }
        QCheckBox#CutoutOptionCheck:hover{
            background:#FFFFFF;
            border:1px solid #60A5FA;
        }
        QCheckBox#CutoutOptionCheck:disabled{
            color:#94A3B8;
            background:#F1F5F9;
            border-color:#E2E8F0;
        }
        QCheckBox#CutoutOptionCheck::indicator{
            width:18px;
            height:18px;
            border:2px solid #94A3B8;
            border-radius:5px;
            background:#FFFFFF;
        }
        QCheckBox#CutoutOptionCheck::indicator:hover{
            border-color:#4F46E5;
        }
        QCheckBox#CutoutOptionCheck::indicator:checked{
            background:#4F46E5;
            border-color:#4F46E5;
        }
        QCheckBox#CutoutOptionCheck::indicator:checked:disabled{
            background:#A5B4FC;
            border-color:#A5B4FC;
        }
        QPushButton{background:#111827;color:white;border:none;border-radius:10px;padding:8px 12px;font-weight:800;}
        QComboBox{
            background:#F8FAFC;
            color:#334155;
            border:1px solid #CBD5E1;
            border-radius:9px;
            padding:4px 18px 4px 8px;
            font-weight:800;
            min-height:22px;
        }
        QComboBox:hover{background:#FFFFFF;border:1px solid #60A5FA;}
        QComboBox::drop-down{
            width:18px;
            border:none;
            border-top-right-radius:9px;
            border-bottom-right-radius:9px;
        }
        QComboBox::down-arrow{
            image:none;
            width:0px;
            height:0px;
            border-left:5px solid transparent;
            border-right:5px solid transparent;
            border-top:6px solid #64748B;
            margin-right:5px;
        }
        QComboBox QAbstractItemView{
            background:#FFFFFF;
            color:#0F172A;
            border:1px solid #CBD5E1;
            border-radius:10px;
            padding:8px;
            outline:none;
            selection-background-color:#DBEAFE;
            selection-color:#1E3A8A;
        }
        QComboBox QAbstractItemView::item{
            min-height:28px;
            padding:6px 10px;
            border-bottom:1px solid #F1F5F9;
        }
        QPushButton:hover{background:#0F766E;} QPushButton:pressed{background:#115E59;}
        QPushButton#ModeSwitch{background:#E2E8F0;color:#475569;border:1px solid #CBD5E1;border-radius:10px;padding:9px 22px;font-weight:900;}
        QPushButton#ModeSwitch:hover{background:#CBD5E1;color:#0F172A;}
        QPushButton#ModeSwitch[active="true"]{background:#4F46E5;color:#FFFFFF;border:1px solid #4F46E5;}
        QTableWidget{background:#FFFFFF;alternate-background-color:#F8FAFC;border:none;gridline-color:#E2E8F0;selection-background-color:#DBEAFE;selection-color:#0F172A;border-radius:12px;}
        QHeaderView::section{background:#F1F5F9;color:#334155;padding:10px;border:none;border-right:1px solid #E2E8F0;font-weight:900;}
        QTableWidget::item{padding:8px;}
        QTextEdit#Console{background:#020617;color:#22C55E;border:1px solid #1E293B;border-radius:14px;padding:10px;font-family:Consolas,"Microsoft YaHei UI";font-size:12px;min-height:0px;}
        QSplitter#LogSplitter::handle:vertical{background:#CBD5E1;height:8px;border-radius:4px;margin:2px 60px;}
        QSplitter#LogSplitter::handle:vertical:hover{background:#64748B;}
        QLineEdit#HeaderFilterInput{
            background:#F8FAFC;
            color:#334155;
            border:1px solid #CBD5E1;
            border-radius:9px;
            padding:4px 8px;
            font-weight:800;
            min-height:22px;
            min-width:82px;
        }
        QLineEdit#HeaderFilterInput:focus{
            background:#FFFFFF;
            border:1px solid #60A5FA;
        }
        QScrollBar:vertical{background:#EEF2F7;width:10px;border-radius:5px;} QScrollBar::handle:vertical{background:#CBD5E1;border-radius:5px;}
        QScrollBar:horizontal{background:#EEF2F7;height:10px;border-radius:5px;} QScrollBar::handle:horizontal{background:#CBD5E1;border-radius:5px;}
        QLabel#PaginationTotal,QLabel#PaginationStatus{color:#64748B;font-weight:800;}
        QPushButton#PageNavBtn,QPushButton#PageBtn{
            background:#FFFFFF;color:#475569;border:1px solid #CBD5E1;border-radius:8px;padding:4px 10px;font-weight:900;
        }
        QPushButton#PageNavBtn:hover,QPushButton#PageBtn:hover{background:#F1F5F9;border-color:#94A3B8;}
        QPushButton#PageNavBtn:disabled{color:#CBD5E1;background:#F8FAFC;border-color:#E2E8F0;}
        QPushButton#PageCurrent{background:#4F46E5;color:#FFFFFF;border:1px solid #4F46E5;border-radius:8px;padding:4px 10px;font-weight:900;}
        QPushButton#PageEllipsis{background:transparent;color:#94A3B8;border:none;font-weight:900;}
        QComboBox#PageSizeCombo{min-width:105px;}
        QLineEdit#PageJumpInput{background:#FFFFFF;color:#0F172A;border:1px solid #CBD5E1;border-radius:8px;padding:4px 8px;font-weight:800;}
        QLineEdit#PageJumpInput:focus{border:1px solid #4F46E5;}
        """


    def make_image_item(self,text="",path=""):
        # 图片列只显示1:1缩略图，不显示文件名/路径/URL，减少表格占用和卡顿。
        item=QTableWidgetItem(""); item.setTextAlignment(Qt.AlignCenter)
        if path and os.path.exists(path):
            pix=QPixmap(path)
            if not pix.isNull(): item.setIcon(QIcon(pix.scaled(72,72,Qt.KeepAspectRatio,Qt.SmoothTransformation)))
        return item

    def make_status_item(self,status):
        item=QTableWidgetItem(status); item.setTextAlignment(Qt.AlignCenter)
        if self.is_failed_status(status):
            item.setForeground(QBrush(QColor("#DC2626")))
        elif status.startswith("下载原图中") or status in ("等待中","等待下载原图","等待提取","下载原图中","等待重试"):
            item.setForeground(QBrush(QColor("#EA580C")))
        elif "完成" in status:
            item.setForeground(QBrush(QColor("#16A34A")))
        else:
            item.setForeground(QBrush(QColor("#2563EB")))
        return item

    def is_failed_status(self,status):
        status=str(status or "")
        return any(k in status for k in ("失败","异常","不存在","API Key未填写","未知结束","出错"))

    def is_running_status(self,status):
        status=str(status or "")
        if not status or self.is_failed_status(status) or "完成" in status:
            return False
        return status not in ("等待中","等待下载原图","等待提取","等待重试") and not status.startswith("下载原图中")

    def enqueue_table_rows(self,items):
        self.pending_insert_items.extend(items)
        self.update_stats()

    def _to_bool(self, value):
        if isinstance(value, str):
            return value.strip().lower() in ("1","true","yes","y","是","热销","热销款","hot","hotsale","hot_sale")
        return bool(value)

    def make_text_item(self,text,align=Qt.AlignCenter):
        item=QTableWidgetItem(str(text if text is not None else ""))
        item.setTextAlignment(align)
        return item

    def flush_table_insert(self):
        if not self.pending_insert_items:
            return
        n=min(120,len(self.pending_insert_items))
        added=False
        for _ in range(n):
            raw=self.pending_insert_items.pop(0)
            info=raw if isinstance(raw,dict) else {"url":str(raw)}
            url=str(info.get("url","")).strip()
            if not url:
                continue
            if any(x.get("url","")==url for x in self.all_rows):
                continue
            meta={
                "url":url,
                "origin":"",
                "output":"",
                "title":str(info.get("title","") or ""),
                "sales":info.get("sales",0) or 0,
                "isHot":self._to_bool(info.get("isHot", info.get("hotSale", info.get("hot", False)))),
                "productId":str(info.get("productId","") or ""),
                "price":str(info.get("price","") or ""),
                "api_name":"",
                "status":self.pending_status.pop(url,"等待下载原图")
            }
            origin=self.pending_origin.pop(url, str(info.get("origin", info.get("file", "")) or ""))
            output,status_out=self.pending_output.pop(url,("","")) if url in self.pending_output else ("","")
            if status_out:
                meta["status"]=status_out
            meta["origin"]=origin
            meta["output"]=output
            self.all_rows.append(meta)
            added=True
        if added:
            self.all_rows.sort(key=lambda x:int(x.get("_queueSeq",0)))
            self.apply_status_filter(reset_page=False)
            self.update_stats()

    def render_current_page(self):
        status_mode=self.状态筛选框.currentText() if hasattr(self,"状态筛选框") else "全部状态"
        hot_mode=self.热销筛选框.currentText() if hasattr(self,"热销筛选框") else "全部"
        sales_mode=self.销量筛选输入.text() if hasattr(self,"销量筛选输入") else ""
        filtered=[]
        for idx,data in enumerate(self.all_rows):
            if (
                self._status_matches_filter(data.get("status",""),status_mode)
                and self._hot_matches_filter(data.get("isHot",False),hot_mode)
                and self._sales_matches_filter(data.get("sales",0),sales_mode)
            ):
                filtered.append(idx)
        self.current_visible_indices=filtered
        # 分页只负责显示，不参与 ImageReceiver.q、预下载队列或 API 槽位计算。
        if self.pagination.total_items!=len(filtered):
            self.pagination.setTotalItems(len(filtered))
        page=self.pagination.getCurrentPage()
        size=self.pagination.getPageSize()
        start=(page-1)*size
        end=start+size
        page_indices=filtered[start:end]

        self.图片表格.setUpdatesEnabled(False)
        try:
            self.图片表格.setRowCount(0)
            self.url_to_row.clear()
            self.row_paths.clear()
            for view_row, data_index in enumerate(page_indices):
                data=self.all_rows[data_index]
                url=data.get("url","")
                self.图片表格.insertRow(view_row)
                self.图片表格.setRowHeight(view_row,80)
                self.url_to_row[url]=view_row
                self.row_paths[view_row]=data
                self.图片表格.setItem(view_row,0,self.make_image_item("",data.get("origin","")))
                self.图片表格.setItem(view_row,1,self.make_image_item("",data.get("output","")))
                self.图片表格.setItem(view_row,2,self.make_text_item(data.get("title",""),Qt.AlignVCenter|Qt.AlignLeft))
                self.图片表格.setItem(view_row,3,self.make_text_item(data.get("sales",0)))
                self.图片表格.setItem(view_row,4,self.make_text_item("是" if self._to_bool(data.get("isHot",False)) else "否"))
                self.图片表格.setItem(view_row,5,self.make_text_item(data.get("productId","")))
                self.图片表格.setItem(view_row,6,self.make_text_item(data.get("api_name","")))
                self.图片表格.setItem(view_row,7,self.make_status_item(data.get("status","")))
        finally:
            self.图片表格.setUpdatesEnabled(True)
        self.position_status_filter()

    def on_page_size_changed(self,size):
        self.pagination.current_page=1
        self.render_current_page()

    def _find_data_by_url(self,url):
        for data in self.all_rows:
            if data.get("url","")==url:
                return data
        return None

    def _find_data_index_by_url(self,url):
        for i,data in enumerate(self.all_rows):
            if data.get("url","")==url:
                return i
        return -1

    def refresh_row_map(self):
        self.url_to_row.clear()
        new={}
        for row in range(self.图片表格.rowCount()):
            old=self.row_paths.get(row,{})
            url=old.get("url","")
            if url:
                self.url_to_row[url]=row
                new[row]=old
        self.row_paths=new

    def update_task_api_assigned(self,url,api_name):
        data=self._find_data_by_url(url)
        if data is not None:
            data["api_name"]=api_name
        row=self.url_to_row.get(url)
        if row is not None:
            self.图片表格.setItem(row,6,self.make_text_item(api_name))

    def update_task_status(self,url,status):
        # 图生图和批量抠图复用同一个 task_status 信号；使用任务前缀区分。
        if str(url or "").startswith("img2img-"):
            self.on_img2img_task_status(url,status)
            return
        if str(url or "").startswith("cutout-"):
            self.on_cutout_task_status(url,status)
            return
        data=self._find_data_by_url(url)
        if data is not None:
            data["status"]=status
        else:
            self.pending_status[url]=status
            return
        row=self.url_to_row.get(url)
        if row is not None:
            self.图片表格.setItem(row,7,self.make_status_item(status))
        self.schedule_stats_filter_update(reset_page=False)

    def mark_task_started(self,url,origin_path):
        data=self._find_data_by_url(url)
        if data is None:
            self.pending_origin[url]=origin_path
            self.pending_status[url]="等待提取"
            return
        data["origin"]=origin_path
        data["status"]="等待提取"
        row=self.url_to_row.get(url)
        if row is not None:
            self.row_paths[row]=data
            self.图片表格.setItem(row,0,self.make_image_item("",origin_path))
            self.图片表格.setItem(row,7,self.make_status_item("等待提取"))
        self.schedule_stats_filter_update(reset_page=False)

    def mark_task_finished(self,url,output_path,status):
        data=self._find_data_by_url(url)
        if data is None:
            if output_path:
                self.pending_output[url]=(output_path,status)
            self.pending_status[url]=status
            return
        if output_path:
            data["output"]=output_path
        data["status"]=status
        row=self.url_to_row.get(url)
        if row is not None:
            self.row_paths[row]=data
            if output_path:
                self.图片表格.setItem(row,1,self.make_image_item("",output_path))
            self.图片表格.setItem(row,7,self.make_status_item(status))
        self.schedule_stats_filter_update(reset_page=False)
        try:
            self.floating_icon.update()
        except:
            pass

    def schedule_stats_filter_update(self, reset_page=False):
        try:
            self._pending_filter_reset = bool(getattr(self, "_pending_filter_reset", False) or reset_page)
            if hasattr(self, "status_refresh_timer") and not self.status_refresh_timer.isActive():
                self.status_refresh_timer.start(250)
        except:
            try:
                self.update_stats()
            except:
                pass

    def flush_stats_filter_update(self):
        reset_page=bool(getattr(self,"_pending_filter_reset",False))
        self._pending_filter_reset=False
        self.update_stats()
        try:
            status_mode=self.状态筛选框.currentText() if hasattr(self,"状态筛选框") else "全部状态"
            hot_mode=self.热销筛选框.currentText() if hasattr(self,"热销筛选框") else "全部"
            sales_mode=self.销量筛选输入.text() if hasattr(self,"销量筛选输入") else ""
            # 只有启用筛选时才重刷整张表，普通运行状态直接更新当前可见单元格，明显降低卡顿。
            if status_mode!="全部状态" or hot_mode!="全部" or str(sales_mode).strip():
                self.apply_status_filter(reset_page=reset_page)
        except:
            pass

    def position_status_filter(self):
        try:
            header=self.图片表格.horizontalHeader()
            hh=max(24,header.height()-6)

            # 销量列：自定义输入，大于多少销量
            x_sales=header.sectionViewportPosition(3)+6
            w_sales=max(90,header.sectionSize(3)-12)
            self.销量筛选输入.setGeometry(x_sales,3,w_sales,hh)

            # 热销款列筛选
            x_hot=header.sectionViewportPosition(4)+6
            w_hot=max(78,header.sectionSize(4)-12)
            self.热销筛选框.setGeometry(x_hot,3,w_hot,hh)

            # 状态列筛选
            x_status=header.sectionViewportPosition(7)+6
            w_status=max(88,header.sectionSize(7)-12)
            self.状态筛选框.setGeometry(x_status,3,w_status,hh)

            self.销量筛选输入.raise_()
            self.热销筛选框.raise_()
            self.状态筛选框.raise_()
        except:
            pass

    def _sales_matches_filter(self,sales,threshold_text):
        try:
            threshold_text=str(threshold_text or "").strip()
            if not threshold_text:
                return True
            n=int(float(str(sales).replace(",","").strip() or 0))
            threshold=int(threshold_text)
            return n>threshold
        except:
            return True

    def _hot_matches_filter(self,is_hot,mode):
        hot=self._to_bool(is_hot)
        if mode=="是":
            return hot
        if mode=="否":
            return not hot
        return True

    def _status_matches_filter(self,status,mode):
        status=str(status or "")
        if mode=="全部状态":
            return True
        if mode=="成功":
            return "完成" in status
        if mode=="失败":
            return self.is_failed_status(status)
        if mode=="等待中":
            return status in ("等待中","等待下载原图","等待提取","等待重试") or status.startswith("下载原图中")
        if mode=="提取中":
            return (not self.is_failed_status(status)) and ("完成" not in status) and bool(status) and not (status in ("等待中","等待下载原图","等待提取","等待重试") or status.startswith("下载原图中"))
        if mode=="其他状态":
            return not (
                "完成" in status or
                self.is_failed_status(status) or
                status in ("等待中","等待下载原图","等待提取","等待重试") or
                status.startswith("下载原图中")
            )
        return True

    def apply_status_filter(self,reset_page=True):
        try:
            if reset_page and hasattr(self,"pagination"):
                self.pagination.current_page=1
            self.render_current_page()
        except:
            pass

    def open_success_folder(self):
        folder=os.path.join(os.getcwd(),"提取印花完成")
        os.makedirs(folder,exist_ok=True)
        try:
            if sys.platform.startswith("win"):
                os.startfile(folder)
            elif sys.platform=="darwin":
                import subprocess
                subprocess.Popen(["open",folder])
            else:
                import subprocess
                subprocess.Popen(["xdg-open",folder])
            打印输出(f"已打开AI成功图文件夹：{folder}")
        except Exception as e:
            打印输出(f"打开文件夹失败：{e}")

    def retry_success_row(self,row):
        if row<0 or row>=self.图片表格.rowCount():
            return False
        status_item=self.图片表格.item(row,7)
        status=status_item.text() if status_item else ""
        if "完成" not in status:
            return False
        info=self._row_info_for_retry(row)
        url=info.get("url","")
        origin=self.row_paths.get(row,{}).get("origin","")
        output=self.row_paths.get(row,{}).get("output","")
        product_id=str(info.get("productId","") or "").strip()
        if not url or not 图片接收器实例:
            return False
        try:
            if output and os.path.exists(output):
                os.remove(output)
                打印输出(f"已删除AI成功图：{output}")
        except Exception as e:
            打印输出(f"删除AI图失败：{e}")
        try:
            if product_id:
                产品ID数据库.删除(product_id)
                打印输出(f"已移除产品ID完成记录，准备重新AI：{product_id}")
        except Exception as e:
            打印输出(f"移除产品ID记录失败：{e}")
        self.row_paths[row]["output"]=""
        self.row_paths[row]["status"]="等待重试"
        self.图片表格.setItem(row,1,self.make_image_item("", ""))
        self.图片表格.setItem(row,7,self.make_status_item("等待重试"))
        ok,msg=图片接收器实例.重新加入失败任务(info,origin)
        if not ok:
            self.图片表格.setItem(row,7,self.make_status_item(f"重试失败：{msg}"))
        self.update_stats()
        self.apply_status_filter()
        return ok


    def show_table_menu(self,pos):
        row=self.图片表格.rowAt(pos.y())
        if row<0: return
        status=self.图片表格.item(row,7).text() if self.图片表格.item(row,7) else ""
        menu=QMenu(self)
        retry_act=menu.addAction("重新加入失败任务")
        retry_success_act=menu.addAction("删除AI图并重新加入队列AI")
        del_act=menu.addAction("删除该未提取原图")
        can_retry=self.is_failed_status(status)
        can_retry_success=("完成" in status)
        can_delete=status in ("等待中","等待下载原图","下载原图中","下载原图中 1/5","下载原图中 2/5","下载原图中 3/5","下载原图中 4/5","下载原图中 5/5","等待提取","等待重试")
        if not can_retry: retry_act.setEnabled(False)
        if not can_retry_success: retry_success_act.setEnabled(False)
        if not can_delete: del_act.setEnabled(False)
        res=menu.exec_(self.图片表格.viewport().mapToGlobal(pos))
        if res==retry_act and can_retry:
            self.retry_failed_row(row)
        elif res==retry_success_act and can_retry_success:
            self.retry_success_row(row)
        elif res==del_act and can_delete:
            url=self.row_paths.get(row,{}).get("url","")
            if 图片接收器实例 and 图片接收器实例.删除等待任务(url):
                self.图片表格.removeRow(row); self.rebuild_paths_after_remove(row); self.update_stats(); self.apply_status_filter()

    def rebuild_paths_after_remove(self,removed_row):
        old=dict(self.row_paths); self.row_paths={}
        for r,d in old.items():
            if r<removed_row: self.row_paths[r]=d
            elif r>removed_row: self.row_paths[r-1]=d
        self.refresh_row_map()

    def clear_pending_tasks(self):
        """清空未提取改为后台执行，避免主线程遍历队列/删文件时卡住界面。"""
        if not 图片接收器实例:
            return
        self.清空等待按钮.setEnabled(False)
        self.清空等待按钮.setText("清空中...")
        打印输出("正在后台清空未提取任务...")
        def worker():
            removed=[]
            try:
                removed=图片接收器实例.清空等待任务() or []
            except Exception as e:
                打印输出(f"清空未提取任务异常：{e}")
            try:
                print_signal.bulk_clear_done.emit(list(removed))
            except Exception as e:
                打印输出(f"清空未提取回传界面失败：{e}")
        threading.Thread(target=worker,daemon=True).start()

    def on_bulk_clear_done(self, removed):
        try:
            removed=removed or []
            if not removed:
                打印输出("没有等待中的任务可清空")
                return
            s=set(removed)
            self.all_rows=[d for d in self.all_rows if d.get("url","") not in s]
            self.render_current_page()
            self.update_stats()
        finally:
            self.清空等待按钮.setEnabled(True)
            self.清空等待按钮.setText("清空未提取")

    def hide_preview(self):
        try:
            self.preview_row=-1
            self.preview_col=-1
            # 这里只关闭印花提取表格自己打开的预览，不能影响图生图缩略图。
            self.preview.hide_for_owner(getattr(self,"图片表格",None))
        except:
            pass

    def show_hover_preview(self,row,column):
        data=self.row_paths.get(row,{})
        path=data.get("origin","") if column==0 else data.get("output","") if column==1 else ""
        item=self.图片表格.item(row,column)
        if path and item and os.path.exists(path):
            rect=self.图片表格.visualItemRect(item)
            self.preview_row=row
            self.preview_col=column
            self.preview.show_image(
                path,
                self.图片表格.viewport().mapToGlobal(rect.bottomRight()),
                owner=self.图片表格
            )
        else:
            self.hide_preview()

    def check_preview_still_valid(self):
        if not self.preview.isVisible():
            return
        # 该定时器只负责印花提取表格。图生图缩略图拥有预览时必须跳过，
        # 否则会因为鼠标不在印花提取表格里而每 300ms 误关闭一次。
        try:
            if self.preview.preview_owner is not getattr(self,"图片表格",None):
                return
        except Exception:
            return
        try:
            gpos=QCursor.pos()
            local=self.图片表格.viewport().mapFromGlobal(gpos)
            if not self.图片表格.viewport().rect().contains(local):
                self.hide_preview()
                return
            idx=self.图片表格.indexAt(local)
            if (not idx.isValid()) or idx.row()!=self.preview_row or idx.column()!=self.preview_col or idx.column() not in (0,1):
                self.hide_preview()
                return
            data=self.row_paths.get(idx.row(),{})
            path=data.get("origin","") if idx.column()==0 else data.get("output","")
            if not path or not os.path.exists(path):
                self.hide_preview()
        except:
            self.hide_preview()

    def eventFilter(self,obj,event):
        """安全处理表格预览和控制台事件。

        Qt 销毁控件时，Python 包装对象可能比底层 C++ 对象存活得更久。
        所以这里不能直接执行 self.图片表格.viewport() 来判断来源，
        必须使用初始化时保存的 viewport 引用，并捕获销毁阶段的 RuntimeError。
        """
        try:
            table_viewport=getattr(self,"_图片表格视口",None)
            if table_viewport is not None and obj is table_viewport:
                table=getattr(self,"图片表格",None)
                if table is None:
                    return False
                if event.type() in (QEvent.Leave,QEvent.Wheel,QEvent.Hide,QEvent.Resize,QEvent.Destroy):
                    self.hide_preview()
                elif event.type()==QEvent.MouseMove:
                    idx=table.indexAt(event.pos())
                    if (not idx.isValid()) or idx.column() not in (0,1):
                        self.hide_preview()
                return False
        except RuntimeError:
            # 控件正在被 Qt 回收，忽略最后一批事件即可。
            try:
                self.hide_preview()
            except:
                pass
            return False
        except Exception:
            return False

        try:
            console=getattr(self,"多行文本框",None)
            if console is not None and obj is console and event.type() in (
                QEvent.KeyPress,QEvent.KeyRelease,QEvent.InputMethod,QEvent.InputMethodQuery
            ):
                return True
        except RuntimeError:
            return False
        return False

    def _row_info_for_retry(self,row):
        d=dict(self.row_paths.get(row,{}) or {})
        return {
            "url":d.get("url",""),
            "title":d.get("title",""),
            "sales":d.get("sales",0),
            "isHot":d.get("isHot",False),
            "productId":d.get("productId",""),
            "price":d.get("price","")
        }

    def retry_failed_row(self,row):
        if row<0 or row>=self.图片表格.rowCount():
            return False
        status_item=self.图片表格.item(row,7)
        status=status_item.text() if status_item else ""
        if not self.is_failed_status(status):
            return False
        info=self._row_info_for_retry(row)
        url=info.get("url","")
        origin=self.row_paths.get(row,{}).get("origin","")
        if not url or not 图片接收器实例:
            return False
        self.row_paths[row]["output"]=""
        self.row_paths[row]["status"]="等待重试"
        self.图片表格.setItem(row,1,self.make_image_item("", ""))
        self.图片表格.setItem(row,7,self.make_status_item("等待重试"))
        ok,msg=图片接收器实例.重新加入失败任务(info,origin)
        if not ok:
            self.图片表格.setItem(row,7,self.make_status_item(f"重试失败：{msg}"))
        self.update_stats()
        self.apply_status_filter(reset_page=False)
        return ok

    def retry_failed_tasks(self):
        """失败重试改为后台执行。
        先在主线程快速标记状态，再由后台线程逐个重新入队，避免大量失败任务时界面卡住。
        """
        if not 图片接收器实例:
            return
        tasks=[]
        for data in list(self.all_rows):
            status=str(data.get("status","") or "")
            if self.is_failed_status(status):
                info={
                    "url":data.get("url",""),
                    "title":data.get("title",""),
                    "sales":data.get("sales",0),
                    "isHot":data.get("isHot",False),
                    "productId":data.get("productId",""),
                    "price":data.get("price","")
                }
                origin=data.get("origin","")
                url=info.get("url","")
                if not url:
                    continue
                data["output"]=""
                data["status"]="等待重试"
                tasks.append((url,info,origin))
                row=self.url_to_row.get(url)
                if row is not None:
                    self.图片表格.setItem(row,1,self.make_image_item("", ""))
                    self.图片表格.setItem(row,7,self.make_status_item("等待重试"))
        self.update_stats()
        self.apply_status_filter(reset_page=False)
        if not tasks:
            打印输出("没有可重新加入的失败任务")
            return

        self.失败重试按钮.setEnabled(False)
        self.失败重试按钮.setText("重试中...")
        打印输出(f"正在后台重新加入失败任务：{len(tasks)} 个")
        def worker(items):
            count=0
            for url,info,origin in items:
                try:
                    ok,msg=图片接收器实例.重新加入失败任务(info,origin)
                    if ok:
                        count+=1
                        print_signal.retry_row_update.emit(url,"等待下载原图" if not origin else "等待提取")
                    else:
                        print_signal.retry_row_update.emit(url,f"重试失败：{msg}")
                except Exception as e:
                    print_signal.retry_row_update.emit(url,f"重试异常：{e}")
            print_signal.bulk_retry_done.emit(count)
        threading.Thread(target=worker,args=(tasks,),daemon=True).start()

    def on_retry_row_update(self,url,status):
        data=self._find_data_by_url(url)
        if data is not None:
            data["status"]=status
        row=self.url_to_row.get(url)
        if row is not None:
            self.图片表格.setItem(row,7,self.make_status_item(status))
        self.schedule_stats_filter_update(reset_page=False)

    def on_bulk_retry_done(self,count):
        try:
            if count:
                打印输出(f"已重新加入失败任务：{count} 个")
            else:
                打印输出("没有成功重新加入的失败任务")
        finally:
            self.失败重试按钮.setEnabled(True)
            self.失败重试按钮.setText("失败重试")

    def update_stats(self):
        wait=doing=done=failed=0
        rows=self.all_rows if hasattr(self,"all_rows") else []
        for data in rows:
            status=str(data.get("status","") or "")
            if self.is_failed_status(status):
                failed+=1
            elif status in ("等待中","等待下载原图","等待提取","等待重试") or status.startswith("下载原图中"):
                wait+=1
            elif "完成" in status:
                done+=1
            elif status:
                doing+=1
        self.任务统计.setText(f"等待：{wait}  |  提取中：{doing}  |  完成：{done}  |  失败：{failed}")


    def get_generation_counts(self):
        wait=doing=done=failed=0
        rows=self.all_rows if hasattr(self,"all_rows") else []
        for data in rows:
            status=str(data.get("status","") or "")
            if self.is_failed_status(status):
                failed+=1
            elif "完成" in status:
                done+=1
            elif status in ("等待中","等待下载原图","等待提取","等待重试") or status.startswith("下载原图中"):
                wait+=1
            elif status:
                doing+=1
        return wait,doing,done,failed

    def hide_to_floating_icon(self):
        self.hide_preview()
        self.hide()
        self.floating_icon.show_at_right()

    def restore_from_floating_icon(self):
        try:
            self.floating_icon.hide()
        except:
            pass
        self.setWindowFlags(Qt.Window)
        self.setWindowOpacity(1)
        self.show()
        self.showNormal()
        self.raise_()
        self.activateWindow()



    def update_progress(self,value): self.progress.setValueSmoothly(value,150)
    def append_to_textedit_yc(self):
        self.hide_to_floating_icon()
    def append_to_textedit_xs(self):
        self.restore_from_floating_icon()

    def enqueue_console_log(self,text):
        try:
            with self._console_buffer_lock:
                self._console_buffer.append(str(text))
                # 极端高频日志时丢弃最旧缓存，避免内存上涨和界面卡死。
                if len(self._console_buffer)>2000:
                    self._console_buffer=self._console_buffer[-1200:]
        except:
            self.append_to_textedit(str(text))

    def flush_console_logs(self):
        try:
            with self._console_buffer_lock:
                if not self._console_buffer:
                    return
                logs=self._console_buffer[:300]
                del self._console_buffer[:300]
            self.append_to_textedit("\n".join(logs))
        except Exception:
            pass

    def append_to_textedit(self,text):
        max_lines=3000
        self.多行文本框.setUpdatesEnabled(False)
        try:
            doc=self.多行文本框.document(); blocks=doc.blockCount()
            if blocks>=max_lines:
                cursor=QTextCursor(doc); cursor.movePosition(QTextCursor.Start)
                cursor.movePosition(QTextCursor.Down,QTextCursor.MoveAnchor,blocks-max_lines+1)
                cursor.movePosition(QTextCursor.Start,QTextCursor.KeepAnchor); cursor.removeSelectedText()
            cursor=self.多行文本框.textCursor()
            cursor.movePosition(QTextCursor.End)
            if not doc.isEmpty():
                cursor.insertText("\n")
            cursor.insertText(str(text))
            self.多行文本框.setTextCursor(cursor)
            sb=self.多行文本框.verticalScrollBar(); sb.setValue(sb.maximum())
        finally:
            self.多行文本框.setUpdatesEnabled(True)

    def on_concurrency_changed(self):
        global AI并发数
        try:
            v=int(self.并发数.text().replace(' ',''))
            if 1<=v<=3:
                AI并发数=v
                保存配置("concurrency", str(v))
                self.setWindowTitle(f"谷歌图片下载接收器   当前AI并发数 【{v}】 张")
                打印输出(f"已更新AI并发数：{v}，已保存到本地配置")
            else:
                打印输出(f'并发数支持 1-2-3  当前输入值 {self.并发数.text()} 超出正常值')
                self.并发数.setText("1")
        except:
            self.并发数.setText("1")

    def resizeEvent(self,event):
        super().resizeEvent(event)
        self.position_status_filter()

    def changeEvent(self,event):
        if event.type()==QEvent.WindowStateChange and self.isMinimized():
            QTimer.singleShot(0,self.hide_to_floating_icon)

    def closeEvent(self,event):
        # 点窗口关闭按钮时不退出，隐藏到右侧悬浮接收图标
        event.ignore()
        self.hide_to_floating_icon()

    def real_exit(self):
        self.hide_preview()
        # 在 Qt 删除控件前停止预览定时器并解除事件过滤器，
        # 避免销毁阶段继续访问已删除的 QTableWidget。
        try:
            if hasattr(self,"preview_guard"):
                self.preview_guard.stop()
        except:
            pass
        try:
            viewport=getattr(self,"_图片表格视口",None)
            if viewport is not None:
                viewport.removeEventFilter(self)
        except (RuntimeError,AttributeError):
            pass
        try:
            console=getattr(self,"多行文本框",None)
            if console is not None:
                console.removeEventFilter(self)
        except (RuntimeError,AttributeError):
            pass
        try:
            if hasattr(self,"文生图管理器") and self.文生图管理器.是否运行中():
                self.文生图管理器.停止()
        except:
            pass
        try:
            if hasattr(self,"图生图管理器") and self.图生图管理器.是否运行中():
                self.图生图管理器.停止()
        except:
            pass
        try:
            if hasattr(self,"批量抠图管理器"):
                if self.批量抠图管理器.是否运行中():
                    self.批量抠图管理器.停止()
                self.批量抠图管理器.清理临时预览()
        except:
            pass
        try:
            self.floating_icon.hide()
            self.floating_icon.close()
        except:
            pass
        try:
            产品ID数据库.关闭连接()
            配置数据库.关闭连接()
        except:
            pass
        QApplication.closeAllWindows()
        QApplication.processEvents()
        os._exit(0)
if __name__=='__main__':
    import socket
    def 保证只能运行一个():
        global 单实例锁
        单实例锁 = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            单实例锁.bind(("127.0.0.1", 56321))
            单实例锁.listen(1)
            return True
        except OSError:
            return False
    if 保证只能运行一个():
        try:
            QApplication.setAttribute(Qt.AA_EnableHighDpiScaling)
            QApplication.setAttribute(Qt.AA_UseHighDpiPixmaps)
            app = QApplication(sys.argv)
            window = MainWindow()
            window.show()
            window.showMaximized()
            sys.exit(app.exec_())
        except Exception as e:
            print(e)
            import traceback

            err = traceback.format_exc()
            try:
                with open("启动错误.log", "w", encoding="utf-8") as f:
                    f.write(err)
            except:
                pass
            try:
                app = QApplication.instance() or QApplication(sys.argv)
                QMessageBox.critical(None, "启动失败", err)
            except:
                pass
            sys.exit(1)
    else:
        try:
            app = QApplication.instance() or QApplication(sys.argv)
            QMessageBox.critical(None, "谷歌浏览器图片下载接收器", '已有程序在运行')
        except:
            pass
        sys.exit(1)
