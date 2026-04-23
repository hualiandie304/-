import asyncio
import edge_tts
import streamlit as st
import pandas as pd
import json
import os
import uuid

# -------------------------- 必须第一行 --------------------------
st.set_page_config(page_title="智能背单词", layout="wide")

# ======================================================================
# 【核心】设备ID 存在浏览器本地，永久不丢，手机/电脑通用
# ======================================================================
def get_device_id():
    device_id = st.session_state.get("device_id")
    
    # 第一次打开：生成ID并存在网址里，永久不变
    if not device_id:
        device_id = st.query_params.get("d")
        if not device_id:
            device_id = str(uuid.uuid4())[:12]
        st.query_params["d"] = device_id
        st.session_state.device_id = device_id
    
    return device_id

DEVICE_ID = get_device_id()
WORD_FILE = f"word_lib_{DEVICE_ID}.json"

# ======================================================================
# 词库操作（每个设备独立）
# ======================================================================
def load_words():
    if os.path.exists(WORD_FILE):
        with open(WORD_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return []

def save_words(words):
    with open(WORD_FILE, "w", encoding="utf-8") as f:
        json.dump(words, f, ensure_ascii=False, indent=2)

def add_word(word, meaning):
    words = load_words()
    word = word.strip()
    meaning = meaning.strip()
    for w in words:
        if w["word"].lower() == word.lower():
            return False
    words.append({"word": word, "meaning": meaning})
    save_words(words)
    return True

def delete_word(word):
    words = load_words()
    words = [w for w in words if w["word"].lower() != word.strip().lower()]
    save_words(words)

def clear_words():
    save_words([])

# ======================================================================
# TTS 朗读
# ======================================================================
VOICES = {
    "温柔女声（晓晓）": "zh-CN-XiaoxiaoNeural",
    "清新女声（晓伊）": "zh-CN-XiaoyiNeural",
    "标准男声（云扬）": "zh-CN-YunyangNeural",
    "英语女声（Jenny）": "en-US-JennyNeural"
}

async def tts_save(text, voice, rate):
    comm = edge_tts.Communicate(text, voice, rate=rate)
    await comm.save("temp.mp3")

def create_audio(text, voice_name, speed=1.0):
    voice = VOICES[voice_name]
    rate = f"{int((speed-1)*100):+d}%"
    try:
        loop = asyncio.get_event_loop()
    except RuntimeError:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
    loop.run_until_complete(tts_save(text, voice, rate))

    with open("temp.mp3", "rb") as f:
        b = f.read()
    os.remove("temp.mp3")
    return b

# ======================================================================
# 页面
# ======================================================================
st.title("📚 智能背单词（全设备通用）")

if "current_word" not in st.session_state:
    st.session_state.current_word = 0

tab = st.sidebar.radio("菜单", ["我的词库", "导入单词", "背诵模式", "音频工具"])

# --------------------
# 我的词库
# --------------------
if tab == "我的词库":
    st.subheader("🗄️ 我的词库")
    st.caption(f"设备ID：{DEVICE_ID}")
    words = load_words()
    if words:
        st.dataframe(pd.DataFrame(words), use_container_width=True)
    else:
        st.info("词库为空")

    del_word = st.text_input("输入单词删除")
    if st.button("🗑 删除"):
        delete_word(del_word)
        st.rerun()

    if st.button("⚠️ 清空词库", type="primary"):
        clear_words()
        st.rerun()

# --------------------
# 导入单词
# --------------------
elif tab == "导入单词":
    st.subheader("📥 导入 Excel / CSV")
    file = st.file_uploader("上传", type=["xlsx", "csv"])
    if file:
        try:
            df = pd.read_csv(file) if file.name.endswith("csv") else pd.read_excel(file)
            df.columns = [c.strip().lower() for c in df.columns]
            cnt = 0
            for _, r in df.iterrows():
                w = str(r.get("word", "")).strip()
                m = str(r.get("meaning", "")).strip()
                if w and m and w != "nan":
                    if add_word(w, m):
                        cnt += 1
            st.success(f"导入成功：{cnt} 个")
        except:
            st.error("格式错误")

    st.markdown("---")
    st.subheader("手动添加")
    w = st.text_input("单词")
    m = st.text_input("释义")
    if st.button("➕ 添加"):
        if add_word(w, m):
            st.success("添加成功")
        else:
            st.warning("已存在")

# --------------------
# 背诵
# --------------------
elif tab == "背诵模式":
    st.subheader("🎧 开始背诵")
    words = load_words()
    if not words:
        st.warning("请先导入单词")
    else:
        idx = st.session_state.current_word
        if idx >= len(words):
            st.success("完成！")
            if st.button("重新开始"):
                st.session_state.current_word = 0
                st.rerun()
        else:
            word = words[idx]
            st.markdown(f"## 🔤 {word['word']}")
            st.markdown(f"### 📖 {word['meaning']}")

            speed = st.slider("语速", 0.5, 2.0, 1.0, 0.1)
            voice = st.selectbox("发音", VOICES.keys())
            if st.button("🔊 播放"):
                audio = create_audio(f"{word['word']}。{word['meaning']}", voice, speed)
                st.audio(audio, loop=True)

            ans = st.text_input("拼写单词")
            if ans.strip().lower() == word["word"].lower():
                st.success("正确！")
            elif ans:
                st.error("错误")

            c1, c2 = st.columns(2)
            with c1:
                if st.button("重读"): st.rerun()
            with c2:
                if st.button("下一个"):
                    st.session_state.current_word += 1
                    st.rerun()

# --------------------
# 音频工具
# --------------------
elif tab == "音频工具":
    st.subheader("🔊 文本朗读")
    text = st.text_area("输入文本")
    voice = st.selectbox("发音人", VOICES.keys())
    speed = st.slider("语速", 0.5, 2.0, 1.0, 0.1)
    if st.button("生成音频"):
        audio = create_audio(text, voice, speed)
        st.audio(audio, loop=True)
