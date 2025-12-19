import streamlit as st
import requests
import pandas as pd
import time
import io

# --- 页面配置 ---
st.set_page_config(
    page_title="极速数据抓取工具", 
    layout="wide",
    page_icon="🕷️"
)

# --- 1. 初始化 Session State (核心：用于持久化存储数据) ---
# 只有将数据存在这里，点击下载按钮刷新页面时，数据才不会丢失
if 'data_storage' not in st.session_state:
    st.session_state.data_storage = {
        'artwork': None,  # 作品数据
        'author': None,   # 作者数据
        'adviser': None   # 教师数据
    }

st.title("🕷️ 极速 API 数据抓取工具 (灵活版)")
st.markdown("""
**使用说明**：
1. 在左侧输入 **Cookie** (PHPSESSID)。
2. **勾选**你想要抓取的任务（可以只选其中一个）。
3. 点击“**开始执行选中任务**”。
4. 等待进度条完成后，右侧会出现下载按钮。**点击下载不会导致数据丢失。**
""")

# --- 2. 侧边栏配置 ---
with st.sidebar:
    st.header("1. 身份验证")
    cookie_value = st.text_input("输入 PHPSESSID", type="password", help="网站 Cookie 中的 PHPSESSID 值")
    
    st.header("2. 任务选择")
    check_artwork = st.checkbox("抓取【作品数据】", value=True)
    check_author = st.checkbox("抓取【作品作者】", value=True)
    check_adviser = st.checkbox("抓取【指导教师】", value=True)
    
    st.divider()
    
    st.header("3. 执行操作")
    start_btn = st.button("🚀 开始执行选中任务", type="primary")
    
    # 增加一个清空按钮，方便重置
    if st.button("🗑️ 清空所有缓存"):
        st.session_state.data_storage = {'artwork': None, 'author': None, 'adviser': None}
        st.rerun()

# --- 3. 核心功能函数 ---

def fetch_data(task_key, task_name, api_url, cookie, col_map, col_order, status_box):
    """
    抓取数据并存入 session_state，而不是直接返回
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
    
    status_box.info(f"⏳ [{task_name}] 正在初始化连接...")

    try:
        while True:
            params = {
                "sort": "id", "order": "desc", "offset": str(offset), "limit": str(LIMIT),
                "filter": "{}", "op": "{}", "_": str(int(time.time() * 1000))
            }

            try:
                response = session.get(api_url, params=params, timeout=20)
            except requests.exceptions.RequestException as e:
                status_box.error(f"❌ [{task_name}] 网络连接错误: {e}")
                return

            if response.status_code == 200:
                try:
                    data = response.json()
                except:
                    status_box.error(f"❌ [{task_name}] 响应解析失败，可能是 Cookie 失效。")
                    return

                if "rows" in data:
                    rows = data["rows"]
                    count = len(rows)
                    # 动态更新状态
                    status_box.text(f"🔄 [{task_name}] 正在读取第 {page} 页... (本页 {count} 条 / 总计 {len(all_rows) + count} 条)")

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
                            
                            # 2. 嵌套字段展开 (针对作者/教师里的 artwork 字段)
                            art = item.get('artwork', {})
                            if isinstance(art, dict):
                                flat['artwork_sn'] = art.get('sn', '')
                                flat['artwork_track'] = art.get('track', '')
                                flat['artwork_zb'] = art.get('zb', '')
                                flat['artwork_name_content'] = art.get('name', '')
                            else:
                                flat['artwork_sn'] = flat['artwork_track'] = flat['artwork_zb'] = flat['artwork_name_content'] = ''
                            
                            all_rows.append(flat)

                        # 分页判断
                        if count < LIMIT: 
                            break # 最后一页
                        
                        offset += LIMIT
                        page += 1
                        time.sleep(0.1) # 避免请求过快
                    else:
                        break # 空页
                elif "code" in data and data["code"] == 0:
                     status_box.error(f"❌ [{task_name}] 服务器拒绝: {data.get('msg')}")
                     return
                else:
                    break
            else:
                status_box.error(f"❌ [{task_name}] HTTP 错误: {response.status_code}")
                return

        # --- 处理完成，保存数据 ---
        total = len(all_rows)
        if total > 0:
            df = pd.DataFrame(all_rows)
            
            # 重命名列
            df.rename(columns=col_map, inplace=True)
            
            # 筛选列
            valid_cols = [c for c in col_order if c in df.columns]
            df = df[valid_cols]
            
            # 清洗非法字符 (防止 Excel 报错)
            illegal = r'[\000-\010]|[\013-\014]|[\016-\037]'
            for col in df.select_dtypes(include=['object']).columns:
                df[col] = df[col].astype(str).str.replace(illegal, '', regex=True)

            # --- 关键步骤：存入 Session State ---
            st.session_state.data_storage[task_key] = df
            status_box.success(f"✅ [{task_name}] 抓取成功！共 {total} 条。")
        else:
            status_box.warning(f"⚠️ [{task_name}] 这里的列表是空的 (0 条数据)。")

    except Exception as e:
        status_box.error(f"❌ [{task_name}] 发生未知错误: {e}")

def to_excel(df):
    """将 DataFrame 转换为 Excel 字节流"""
    output = io.BytesIO()
    with pd.ExcelWriter(output, engine='openpyxl') as writer:
        df.to_excel(writer, index=False)
    return output.getvalue()

# --- 4. 界面布局与逻辑 ---

# 创建三列布局
col1, col2, col3 = st.columns(3)

# 任务配置列表
tasks = [
    {
        "col": col1, "key": "artwork", "name": "作品数据", "check": check_artwork,
        "url": "https://xueyuanbei.com/ag.php/artwork/index",
        "map": {'id': 'ID', 'member_id': '用户ID', 'year': '年份', 'sn': '作品编号', 'track': '赛道', 'zb': '组别', 'school': '学校', 'college': '学院', 'name': '作品名称', 'addr': '邮寄地址', 'status_text': '状态', 'cslx': '备注', 'A': 'A轮评分', 'B': 'B轮平均分', 'createtime': '上传时间'},
        "order": ['ID', '用户ID', '年份', '作品编号', '赛道', '组别', '学校', '学院', '作品名称', '邮寄地址', '状态', '备注', 'A轮评分', 'B轮平均分', '上传时间']
    },
    {
        "col": col2, "key": "author", "name": "作品作者", "check": check_author,
        "url": "https://xueyuanbei.com/ag.php/author/index",
        "map": {'id': 'Id', 'artwork_id': '作品ID', 'name': '姓名', 'school': '学校', 'college': '学院', 'major': '系部/专业', 'role': '身份', 'phone': 'Phone', 'email': '邮箱', 'artwork_sn': '作品编号', 'artwork_track': '赛道', 'artwork_zb': '组别', 'artwork_name_content': '作品名称'},
        "order": ['Id', '作品ID', '姓名', '学校', '学院', '系部/专业', '身份', 'Phone', '邮箱', '作品编号', '赛道', '组别', '作品名称']
    },
    {
        "col": col3, "key": "adviser", "name": "指导教师", "check": check_adviser,
        "url": "https://xueyuanbei.com/ag.php/adviser/index",
        "map": {'id': 'ID', 'artwork_id': '作品ID', 'name': '姓名', 'school': '学校', 'college': '学院', 'title': '职称', 'phone': 'Phone', 'email': '邮箱', 'artwork_sn': '作品编号', 'artwork_track': '赛道', 'artwork_zb': '组别', 'artwork_name_content': '作品名称'},
        "order": ['ID', '作品ID', '姓名', '学校', '学院', '职称', 'Phone', '邮箱', '作品编号', '赛道', '组别', '作品名称']
    }
]

# --- 逻辑 A：点击开始按钮时执行抓取 ---
if start_btn:
    if not cookie_value:
        st.warning("请先在左侧输入 Cookie！")
    else:
        # 遍历所有任务
        for t in tasks:
            # 只有当用户勾选了该任务时，才执行抓取
            if t['check']: 
                with t['col']:
                    status_placeholder = st.empty()
                    fetch_data(t['key'], t['name'], t['url'], cookie_value, t['map'], t['order'], status_placeholder)
            else:
                # 如果没勾选，但在之前可能有旧数据，最好清除一下，或者保持不变
                # 这里我们选择什么都不做，保留旧数据或者保持为空
                pass

# --- 逻辑 B：渲染显示区域 (独立于按钮点击) ---
# 这一部分代码位于按钮逻辑之外，因此每次页面刷新（包括点击下载按钮导致的刷新）都会运行
st.divider()

for t in tasks:
    with t['col']:
        st.subheader(f"{t['name']}")
        
        # 检查 Session State 中是否有该任务的数据
        df = st.session_state.data_storage[t['key']]
        
        if df is not None:
            # 有数据 -> 显示成功状态 + 下载按钮 + 预览
            st.success(f"已就绪 ({len(df)} 条)")
            
            st.download_button(
                label=f"📥 下载{t['name']}.xlsx",
                data=to_excel(df),
                file_name=f"{t['name']}.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                key=f"btn_dl_{t['key']}" # 设置唯一的 key，防止组件冲突
            )
            
            with st.expander("👁️ 查看前 5 条数据"):
                st.dataframe(df.head(5))
        else:
            # 无数据 -> 显示占位符
            st.info("等待抓取...")


