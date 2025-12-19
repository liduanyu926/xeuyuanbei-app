import streamlit as st
import requests
import pandas as pd
import time
import io
import re
from bs4 import BeautifulSoup
from PIL import Image

# --- 页面配置 ---
st.set_page_config(
    page_title="学院杯后台数据下载", 
    layout="wide",
    page_icon="🕷️",
    initial_sidebar_state="expanded"
)

# --- CSS 美化注入 ---
def local_css():
    st.markdown("""
    <style>
        /* 全局背景微调 */
        .stApp {
            background-color: #f8f9fa;
        }
        /* 侧边栏样式增强 */
        [data-testid="stSidebar"] {
            background-color: #ffffff;
            border-right: 1px solid #eee;
        }
        /* 按钮圆角和样式 */
        .stButton>button {
            border-radius: 8px;
            font-weight: 600;
        }
        /* 验证码图片容器边框 */
        [data-testid="stImage"] img {
            border-radius: 6px;
            border: 1px solid #ddd;
        }
        /* 标题样式 */
        h1, h2, h3 {
            font-family: 'Helvetica Neue', sans-serif;
            color: #333;
        }
        /* 卡片容器背景 */
        [data-testid="stVerticalBlockBorderWrapper"] {
            background-color: white;
            border-radius: 10px;
            padding: 15px;
            box-shadow: 0 2px 4px rgba(0,0,0,0.05);
        }
    </style>
    """, unsafe_allow_html=True)

local_css()

# --- 1. 初始化 Session State ---
if 'data_storage' not in st.session_state:
    st.session_state.data_storage = {
        'artwork': None, 
        'author': None, 
        'adviser': None
    }

if 'auto_cookie' not in st.session_state:
    st.session_state.auto_cookie = ""

if 'login_session' not in st.session_state:
    st.session_state.login_session = requests.Session()
    st.session_state.login_session.headers.update({
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "X-Requested-With": "XMLHttpRequest"
    })

if 'login_meta' not in st.session_state:
    st.session_state.login_meta = {'token': '', 'captcha_img': None}

# --- 2. 登录与验证模块函数 ---

def refresh_login_resources():
    """刷新登录页面，获取新的 Token 和验证码"""
    login_url = "https://xueyuanbei.com/ag.php/index/login"
    captcha_url = "https://xueyuanbei.com/index.php?s=/captcha"
    
    try:
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8,application/signed-exchange;v=b3;q=0.7",
            "Referer": "https://xueyuanbei.com/"
        }
        
        if "X-Requested-With" in st.session_state.login_session.headers:
            del st.session_state.login_session.headers["X-Requested-With"]

        with st.spinner("正在连接服务器获取验证码..."):
            resp = st.session_state.login_session.get(login_url, headers=headers)
        
        if resp.status_code == 200:
            soup = BeautifulSoup(resp.text, 'html.parser')
            token = None
            token_input = soup.find('input', {'name': '__token__'})
            if token_input:
                token = token_input.get('value')
            if not token:
                meta_token = soup.find('meta', {'name': 'csrf-token'})
                if meta_token: token = meta_token.get('content')
            if not token:
                match = re.search(r'name="__token__"\s+value=["\']([a-zA-Z0-9]+)["\']', resp.text)
                if match: token = match.group(1)

            if token:
                st.session_state.login_meta['token'] = token
                captcha_resp = st.session_state.login_session.get(f"{captcha_url}&r={time.time()}")
                if captcha_resp.status_code == 200:
                    image = Image.open(io.BytesIO(captcha_resp.content))
                    st.session_state.login_meta['captcha_img'] = image
                else:
                    st.error("Token 获取成功，但验证码加载失败")
            else:
                st.error("❌ 无法找到 Token，可能触发了网站反爬。")
        else:
            st.error(f"登录页访问失败: {resp.status_code}")
            
    except Exception as e:
        st.error(f"初始化登录资源失败: {e}")

def perform_login(username, password, captcha_code):
    """执行登录动作"""
    login_api = "https://xueyuanbei.com/ag.php/index/login"
    
    payload = {
        "__token__": st.session_state.login_meta['token'],
        "username": username,
        "password": password,
        "captcha": captcha_code,
        "keeplogin": "1"
    }
    
    try:
        st.session_state.login_session.headers.update({
            "X-Requested-With": "XMLHttpRequest",
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        })
        
        resp = st.session_state.login_session.post(login_api, data=payload)
        
        try:
            res_json = resp.json()
            if res_json.get("code") == 1:
                cookies = st.session_state.login_session.cookies.get_dict()
                if "PHPSESSID" in cookies:
                    st.session_state.auto_cookie = cookies["PHPSESSID"]
                    st.toast(f"登录成功！欢迎回来，{username}", icon="🎉")
                    time.sleep(1)
                    st.rerun()
                else:
                    st.error("登录显示成功，但未获取到 PHPSESSID。")
            else:
                st.error(f"登录失败: {res_json.get('msg')}")
                refresh_login_resources()
                st.rerun()
        except:
            cookies = st.session_state.login_session.cookies.get_dict()
            if "PHPSESSID" in cookies:
                st.session_state.auto_cookie = cookies["PHPSESSID"]
                st.toast("登录成功！", icon="🎉")
                st.rerun()
            else:
                st.error("登录响应异常。")
                
    except Exception as e:
        st.error(f"登录请求发生错误: {e}")

# --- 3. 侧边栏布局 (UI升级) ---
with st.sidebar:
    # st.image("https://img.icons8.com/color/96/spider-man-head.png", width=60)
    st.title("控制台")
    
    st.markdown("---")
    st.subheader("1. 身份验证")
    
    # 登录状态卡片
    if st.session_state.auto_cookie:
        with st.container(border=True):
            st.success(f"✅ 已连接服务器")
            st.caption(f"Session ID: {st.session_state.auto_cookie[:6]}...{st.session_state.auto_cookie[-4:]}")
            if st.button("🚪 退出登录", use_container_width=True):
                st.session_state.auto_cookie = ""
                st.session_state.login_session = requests.Session()
                st.session_state.login_meta = {'token': '', 'captcha_img': None}
                st.rerun()
        final_cookie = st.session_state.auto_cookie
    else:
        # 未登录状态选项卡
        tab_login, tab_cookie = st.tabs(["🔐 账号登录", "🍪 Cookie"])
        
        with tab_login:
            if not st.session_state.login_meta['token']:
                if st.button("🔄 加载登录页面", type="primary", use_container_width=True):
                    refresh_login_resources()
                    st.rerun()
            else:
                with st.container(border=True):
                    username = st.text_input("用户名", placeholder="请输入用户名")
                    password = st.text_input("密码", type="password", placeholder="请输入密码")
                    
                    st.markdown("##### 验证码")
                    # 验证码 UI 优化：图片更大，与刷新按钮并排
                    if st.session_state.login_meta['captcha_img']:
                        # 使用 columns 让图片和刷新按钮布局更合理
                        st.image(st.session_state.login_meta['captcha_img'], use_container_width=True)
                        if st.button("看不清？换一张", use_container_width=True):
                            refresh_login_resources()
                            st.rerun()
                    else:
                        st.info("图片加载中...")
                    
                    captcha_code = st.text_input("输入验证码", placeholder="请输入上方字符", label_visibility="collapsed")
                    
                    st.markdown("---")
                    if st.button("🚀 立即登录", type="primary", use_container_width=True):
                        if not username or not password or not captcha_code:
                            st.warning("请填写完整信息")
                        else:
                            perform_login(username, password, captcha_code)

        with tab_cookie:
            final_cookie = st.text_input("PHPSESSID", type="password", help="直接输入网站 Cookie")

    st.markdown("---")
    st.subheader("2. 任务选择")
    with st.container(border=True):
        check_artwork = st.checkbox("🖼️ 抓取【作品数据】", value=True)
        check_author = st.checkbox("👨‍🎓 抓取【作品作者】", value=True)
        check_adviser = st.checkbox("👨‍🏫 抓取【指导教师】", value=True)
    
    st.markdown("<div style='height: 20px'></div>", unsafe_allow_html=True)
    
    start_btn = st.button("⚡ 开始全速抓取", type="primary", use_container_width=True)
    
    if st.button("🗑️ 清空缓存", use_container_width=True):
        st.session_state.data_storage = {'artwork': None, 'author': None, 'adviser': None}
        st.rerun()

# --- 4. 核心抓取函数 (UI升级：Status Container) ---

def fetch_data(task_key, task_name, api_url, cookie, col_map, col_order):
    """
    现在这个函数不需要传 status_box 了，直接使用 st.status 上下文
    """
    session = requests.Session()
    session.cookies.set("PHPSESSID", cookie)
    session.headers.update({
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "X-Requested-With": "XMLHttpRequest",
        "Referer": api_url
    })

    LIMIT = 2000
    offset = 0
    all_rows = []
    page = 1
    
    # 使用 st.status 创建一个可折叠的状态容器
    with st.status(f"正在抓取 [{task_name}]...", expanded=True) as status:
        # 进度条
        progress_bar = st.progress(0)
        status_text = st.empty()

        try:
            while True:
                params = {
                    "sort": "id", "order": "desc", "offset": str(offset), "limit": str(LIMIT),
                    "filter": "{}", "op": "{}", "_": str(int(time.time() * 1000))
                }

                try:
                    response = session.get(api_url, params=params, timeout=20)
                except requests.exceptions.RequestException as e:
                    status.update(label=f"❌ [{task_name}] 网络连接错误", state="error")
                    st.error(f"连接错误: {e}")
                    return

                if response.status_code == 200:
                    try:
                        data = response.json()
                    except:
                        status.update(label=f"❌ [{task_name}] 认证失效", state="error")
                        st.error("Cookie 可能已过期，请重新登录。")
                        return

                    if "rows" in data:
                        rows = data["rows"]
                        count = len(rows)
                        total_downloaded = len(all_rows) + count
                        
                        # 更新状态文本
                        status_text.write(f"🔄 第 {page} 页 | 本页 {count} 条 | 总计 {total_downloaded} 条")
                        
                        # 模拟进度条效果（因为不知道总数，只能稍微动一下）
                        current_progress = min((page * 10) % 100, 90)
                        progress_bar.progress(current_progress)

                        if count > 0:
                            for item in rows:
                                flat = item.copy()
                                # 1. 时间清洗
                                if 'createtime' in flat and flat['createtime']:
                                    try:
                                        ts = int(flat['createtime'])
                                        dt = pd.to_datetime(ts, unit='s') + pd.Timedelta(hours=8)
                                        flat['createtime'] = dt.strftime('%Y-%m-%d %H:%M:%S')
                                    except: pass
                                
                                # 2. 嵌套字段展开
                                art = item.get('artwork', {})
                                if isinstance(art, dict):
                                    flat['artwork_sn'] = art.get('sn', '')
                                    flat['artwork_track'] = art.get('track', '')
                                    flat['artwork_zb'] = art.get('zb', '')
                                    flat['artwork_name_content'] = art.get('name', '')
                                else:
                                    flat['artwork_sn'] = flat['artwork_track'] = flat['artwork_zb'] = flat['artwork_name_content'] = ''
                                
                                all_rows.append(flat)

                            if count < LIMIT: break
                            offset += LIMIT
                            page += 1
                            time.sleep(0.1)
                        else:
                            break
                    elif "code" in data and data["code"] == 0:
                        status.update(label=f"❌ [{task_name}] 权限拒绝", state="error")
                        st.error(f"服务器消息: {data.get('msg', '未授权')}")
                        return
                    else:
                        break
                else:
                    status.update(label=f"❌ [{task_name}] HTTP {response.status_code}", state="error")
                    st.error(f"HTTP 错误: {response.status_code}")
                    return
            
            # 循环结束，处理数据
            progress_bar.progress(100)
            total = len(all_rows)
            if total > 0:
                df = pd.DataFrame(all_rows)
                rename_dict = {k: v for k, v in col_map.items() if k in df.columns}
                df.rename(columns=rename_dict, inplace=True)
                
                valid_cols = [c for c in col_order if c in df.columns]
                df = df[valid_cols]
                
                illegal = r'[\000-\010]|[\013-\014]|[\016-\037]'
                for col in df.select_dtypes(include=['object']).columns:
                    df[col] = df[col].astype(str).str.replace(illegal, '', regex=True)

                st.session_state.data_storage[task_key] = df
                status.update(label=f"✅ [{task_name}] 完成！共 {total} 条", state="complete", expanded=False)
            else:
                status.update(label=f"⚠️ [{task_name}] 结果为空", state="complete")

        except Exception as e:
            status.update(label=f"❌ [{task_name}] 发生异常", state="error")
            st.error(f"错误详情: {e}")

def to_excel(df):
    output = io.BytesIO()
    with pd.ExcelWriter(output, engine='openpyxl') as writer:
        df.to_excel(writer, index=False)
    return output.getvalue()

# --- 5. 主界面布局 (UI升级：卡片式) ---

st.title("🕷️ 学院杯后台数据下载")
st.markdown("通过左侧控制台登录并配置任务，点击“开始抓取”即可。")
st.markdown("---")

# 任务配置数据
tasks = [
    {
        "key": "artwork", "name": "作品数据", "check": check_artwork,
        "url": "https://xueyuanbei.com/ag.php/artwork/index",
        "icon": "🖼️",
        "map": {'id': 'ID', 'member_id': '用户ID', 'year': '年份', 'sn': '作品编号', 'track': '赛道', 'zb': '组别', 'school': '学校', 'college': '学院', 'name': '作品名称', 'addr': '邮寄地址', 'status_text': '状态', 'cslx': '备注', 'A': 'A轮评分', 'B': 'B轮平均分', 'createtime': '上传时间'},
        "order": ['ID', '用户ID', '年份', '作品编号', '赛道', '组别', '学校', '学院', '作品名称', '邮寄地址', '状态', '备注', 'A轮评分', 'B轮平均分', '上传时间']
    },
    {
        "key": "author", "name": "作品作者", "check": check_author,
        "url": "https://xueyuanbei.com/ag.php/author/index",
        "icon": "👨‍🎓",
        "map": {'id': 'Id', 'artwork_id': '作品ID', 'name': '姓名', 'school': '学校', 'college': '学院', 'major': '系部/专业', 'role': '身份', 'phone': 'Phone', 'email': '邮箱', 'artwork_sn': '作品编号', 'artwork_track': '赛道', 'artwork_zb': '组别', 'artwork_name_content': '作品名称'},
        "order": ['Id', '作品ID', '姓名', '学校', '学院', '系部/专业', '身份', 'Phone', '邮箱', '作品编号', '赛道', '组别', '作品名称']
    },
    {
        "key": "adviser", "name": "指导教师", "check": check_adviser,
        "url": "https://xueyuanbei.com/ag.php/adviser/index",
        "icon": "👨‍🏫",
        "map": {'id': 'ID', 'artwork_id': '作品ID', 'name': '姓名', 'school': '学校', 'college': '学院', 'title': '职称', 'phone': 'Phone', 'email': '邮箱', 'artwork_sn': '作品编号', 'artwork_track': '赛道', 'artwork_zb': '组别', 'artwork_name_content': '作品名称'},
        "order": ['ID', '作品ID', '姓名', '学校', '学院', '职称', 'Phone', '邮箱', '作品编号', '赛道', '组别', '作品名称']
    }
]

# 逻辑：开始抓取
if start_btn:
    if not final_cookie and not st.session_state.auto_cookie:
        st.error("⚠️ 请先在左侧完成登录！")
    else:
        # 使用列布局来并行显示状态（视觉上并行，逻辑上仍是顺序执行）
        cols = st.columns(3)
        for i, t in enumerate(tasks):
            if t['check']: 
                with cols[i]:
                    fetch_data(t['key'], t['name'], t['url'], final_cookie or st.session_state.auto_cookie, t['map'], t['order'])

# 显示结果区域
res_cols = st.columns(3)

for i, t in enumerate(tasks):
    with res_cols[i]:
        # 使用 container 模拟卡片效果
        with st.container(border=True):
            st.markdown(f"#### {t['icon']} {t['name']}")
            df = st.session_state.data_storage[t['key']]
            
            if df is not None:
                st.metric("数据条数", len(df))
                st.download_button(
                    label=f"📥 下载 Excel",
                    data=to_excel(df),
                    file_name=f"{t['name']}.xlsx",
                    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    key=f"btn_dl_{t['key']}",
                    use_container_width=True
                )
                with st.expander("预览前 5 条"):
                    st.dataframe(df.head(5), hide_index=True)
            else:
                st.caption("暂无数据，请勾选并点击开始抓取。")




