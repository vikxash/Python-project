import streamlit as st
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import sqlite3
from sklearn.ensemble import RandomForestRegressor
from sklearn.model_selection import train_test_split
from dotenv import load_dotenv
import google.generativeai as genai
import re  # Needed for email validation

# === Load API Key ===
load_dotenv()
API_KEY = "AIzaSyCCi_-Kt10P9D3as3eiobZdZIhRLDSd8B8"
if not API_KEY:
    st.error("❌ API Key not found. Make sure it is stored in .env as 'GOOGLE_API_KEY'.")
    st.stop()

genai.configure(api_key=API_KEY)
model = genai.GenerativeModel("gemini-2.5-flash")

# === Streamlit Page Config ===
st.set_page_config(page_title="📱 Digital Usage Optimizer", layout="wide")

# === Styling ===
st.markdown("""
    <style>
    .main { background-color: #f8f9fa; }
    .block-container { padding-top: 2rem; padding-bottom: 2rem; }
    .stButton>button { border-radius: 8px; background-color: #4CAF50; color: white; }
    footer {visibility: hidden;}
    .stMainBlockContainer { max-width:1000px; }
    .stSidebar { max-width:200px; }
    </style>
""", unsafe_allow_html=True)

# === Database Setup ===
conn = sqlite3.connect('users.db')
c = conn.cursor()
c.execute('''
    CREATE TABLE IF NOT EXISTS users (
        username TEXT PRIMARY KEY,
        password TEXT,
        email TEXT
    )
''')
conn.commit()

# === Authentication Functions ===
def register_user(username, password, email):
    try:
        c.execute("INSERT INTO users (username, password, email) VALUES (?, ?, ?)", (username, password, email))
        conn.commit()
        return True
    except sqlite3.IntegrityError:
        return False

def login_user(username, password):
    c.execute("SELECT * FROM users WHERE username = ? AND password = ?", (username, password))
    return c.fetchone()

# === Session State Initialization ===
for key in ['logged_in', 'username', 'chat_history']:
    if key not in st.session_state:
        st.session_state[key] = False if key == 'logged_in' else [] if key == 'chat_history' else ""

# === Authentication UI ===
if not st.session_state.logged_in:
    st.sidebar.title("🔐 User Authentication")
    page = st.sidebar.radio("Choose Page", ["Login", "Sign Up"])

    if page == "Login":
        st.title("🔐 Login to Digital Usage Optimizer")
        username = st.text_input("Username")
        password = st.text_input("Password", type="password")
        if st.button("Login"):
            if login_user(username, password):
                st.session_state.logged_in = True
                st.session_state.username = username
                st.success("Login successful!")
                st.rerun()
            else:
                st.error("Invalid username or password.")

    elif page == "Sign Up":
        st.title("📝 Create a New Account")
        new_user = st.text_input("New Username")
        new_pass = st.text_input("New Password", type="password")
        new_email = st.text_input("Email Address")

        if st.button("Sign Up"):
            if not new_user or not new_pass or not new_email:
                st.warning("Please fill all fields.")
            elif not re.match(r"^[\w\.-]+@[\w\.-]+\.\w{2,4}$", new_email):
                st.error("❌ Invalid email format. Please enter a valid email like vikash@gmail.com.")
            elif register_user(new_user, new_pass, new_email):
                st.success("✅ Account created successfully! Please log in.")
            else:
                st.error("❌ Username already exists. Choose a different one.")
else:
    st.sidebar.title(f"👤 Welcome, {st.session_state.username}")
    menu = st.sidebar.radio("Navigation", ["📊 Optimizer", "🤖 Chat Assistant", "🔐 Logout"])

    if menu == "🔐 Logout":
        st.session_state.logged_in = False
        st.session_state.username = ""
        st.session_state.chat_history = []
        st.rerun()

    elif menu == "📊 Optimizer":
        st.title("📊 Digital Usage Optimizer")
        st.markdown("Upload a `.csv` or `.xlsx` file to evaluate screen time impact on academic performance.")
        uploaded_file = st.file_uploader("📁 Upload File", type=['xlsx', 'csv'])

        def generate_advice(social_time, educational_time, total_time):
            advice = []
            if social_time > 180:
                advice.append("⚠️ Too much time on social media. Try to reduce it below 3 hours.")
            else:
                advice.append("✅ Social media usage is within a healthy range.")
            if educational_time < 120:
                advice.append("📚 Try dedicating more time to study apps or websites.")
            else:
                advice.append("🎓 Great commitment to educational activities!")
            if total_time > 360:
                advice.append("🧘‍♀️ You may benefit from screen breaks and more offline time.")
            else:
                advice.append("🕒 Total screen time is at a manageable level.")
            return "\n".join(advice)

        def analyze_sheet(df, sheet_name):
            df.rename(columns={
                'Date': 'Date',
                'Social_media_time': 'Social_Media_Time',
                'Education_time': 'Educational_Time',
                'Total_screen_time': 'Total_Screen_Time'
            }, inplace=True)

            required_cols = ['Date', 'Social_Media_Time', 'Educational_Time', 'Total_Screen_Time']
            if not all(col in df.columns for col in required_cols):
                st.warning(f"❌ Missing required columns in '{sheet_name}'")
                return

            df.dropna(subset=required_cols, inplace=True)
            df['Date'] = pd.to_datetime(df['Date'], errors='coerce')
            df.dropna(subset=['Date'], inplace=True)

            def compute_score(social_time, educational_time, total_time):
                score = 10
                if social_time > 180:
                    score -= (social_time - 180) * 0.02
                elif social_time < 60:
                    score += 0.5
                if educational_time < 120:
                    score -= (120 - educational_time) * 0.05
                else:
                    score += (educational_time - 120) * 0.02
                if total_time > 360:
                    score -= (total_time - 360) * 0.01
                return max(0, min(10, score))

            df['Score'] = df.apply(lambda row: compute_score(
                row['Social_Media_Time'], row['Educational_Time'], row['Total_Screen_Time']
            ), axis=1)

            if len(df) < 5:
                st.warning("⚠️ Not enough data to train a model.")
                return

            X = df[['Social_Media_Time', 'Educational_Time', 'Total_Screen_Time']]
            y = df['Score']
            X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)

            model = RandomForestRegressor(n_estimators=100, random_state=42)
            model.fit(X_train, y_train)

            df['Predicted_Score'] = model.predict(X)
            avg_predicted_score = df['Predicted_Score'].mean()

            st.markdown("## 📘 Overall Analysis Summary")
            col1, col2 = st.columns(2)
            col1.metric("📊 Average Predicted Score", f"{avg_predicted_score:.2f} / 10")
            col2.metric("📆 Records Analyzed", f"{len(df)} days")

            if avg_predicted_score >= 8.5:
                st.success("🟢 Excellent average score! Likely to perform very well overall.")
            elif avg_predicted_score >= 7:
                st.info("🟡 Good average score! On track, but a bit more effort would help.")
            elif avg_predicted_score >= 5:
                st.warning("🟠 Average. Needs more consistency and focus.")
            else:
                st.error("🔴 Low average score. Recommend increasing study time across the board.")

            st.markdown("## 🤩 Overall Personalized Advice")
            avg_social = df['Social_Media_Time'].mean()
            avg_edu = df['Educational_Time'].mean()
            avg_total = df['Total_Screen_Time'].mean()
            st.markdown(generate_advice(avg_social, avg_edu, avg_total))

            with st.expander("🧠 Average Feature Importance"):
                importance_df = pd.DataFrame({
                    'Feature': X.columns,
                    'Importance': model.feature_importances_
                }).sort_values(by='Importance', ascending=False)
                st.bar_chart(importance_df.set_index('Feature'))

            st.markdown("## 🧮 Average Screen Time Breakdown (Donut Chart)")
            avg_other = max(0, avg_total - (avg_social + avg_edu))
            avg_labels = ['Social Media', 'Educational', 'Other Usage']
            avg_values = [avg_social, avg_edu, avg_other]
            avg_colors = ["#41d449", "#ef871e", "#4ac5d8"]

            fig, ax = plt.subplots(figsize=(4, 4))
            wedges, _, _ = ax.pie(
                avg_values,
                labels=None,
                autopct='%1.1f%%',
                startangle=140,
                colors=avg_colors,
                wedgeprops=dict(width=0.4)
            )
            ax.legend(wedges, avg_labels, title="Usage Types", loc="center left", bbox_to_anchor=(1, 0, 0.5, 1))
            ax.add_artist(plt.Circle((0, 0), 0.70, fc='white'))
            ax.axis('equal')
            st.pyplot(fig)

            with st.expander("📈 Full Dataset View with Predictions"):
                st.dataframe(df.sort_values("Date", ascending=False))

        if uploaded_file is not None:
            try:
                if uploaded_file.name.endswith('.csv'):
                    df = pd.read_csv(uploaded_file)
                    analyze_sheet(df, "CSV File")
                else:
                    excel_data = pd.read_excel(uploaded_file, sheet_name=None)
                    available_sheets = list(excel_data.keys())
                    selected_class = st.selectbox("Select Sheet to Analyze", available_sheets)
                    if st.button("Analyze"):
                        analyze_sheet(excel_data[selected_class], selected_class)
            except Exception as e:
                st.error(f"Error reading file: {e}")

    elif menu == "🤖 Chat Assistant":
        st.title("🤖 AI Chat Assistant")

        # === File Upload for Chat Assistant ===
        uploaded_chat_file = st.file_uploader("📁 Upload CSV/XLSX file for AI analysis", type=['csv', 'xlsx'], key="chat_upload")

        file_data = {}
        data_preview = ""

        if uploaded_chat_file:
            try:
                if uploaded_chat_file.name.endswith('.csv'):
                    df = pd.read_csv(uploaded_chat_file)
                    file_data['CSV File'] = df
                else:
                    file_data = pd.read_excel(uploaded_chat_file, sheet_name=None)  # ✅ Read all sheets

                st.success("✅ File uploaded and loaded successfully.")
                st.markdown("### 📄 Sheets / Files Loaded:")
                for sheet_name, sheet_df in file_data.items():
                    st.markdown(f"**{sheet_name}** - {len(sheet_df)} rows")
                    st.dataframe(sheet_df.head())
                    preview_text = sheet_df.head(10).to_string(index=False)
                    data_preview += f"\n--- Sheet: {sheet_name} ---\n{preview_text}\n"

            except Exception as e:
                st.error(f"❌ Failed to read the uploaded file: {e}")

        # Display chat history
        for msg in st.session_state.chat_history:
            role = "🧑 You" if msg["role"] == "user" else "🤖 AI"
            st.markdown(f"**{role}:** {msg['text']}")

        if "chat_input" not in st.session_state:
            st.session_state.chat_input = ""
        if "last_question" not in st.session_state:
            st.session_state.last_question = ""

        with st.form("chat_form"):
            st.text_input("Ask Me something...", key="chat_input")
            submitted = st.form_submit_button("Send")

        if submitted:
            user_input = st.session_state.chat_input.strip()
            if user_input and user_input != st.session_state.last_question:
                st.session_state.last_question = user_input
                st.session_state.chat_history.append({"role": "user", "text": user_input})

                try:
                    with st.spinner("🤖 AI is thinking..."):
                        if file_data:
                            prompt = f"The user uploaded an Excel/CSV file with the following sheets (showing top 10 rows of each):\n{data_preview}\n\nNow answer this question:\n{user_input}"
                        else:
                            prompt = user_input

                        response = model.generate_content(prompt)
                        st.session_state.chat_history.append({"role": "assistant", "text": response.text})
                except Exception as e:
                    import traceback
                    error_msg = traceback.format_exc()
                    st.session_state.chat_history.append({
                        "role": "assistant",
                        "text": f"❌ API call failed:\n```{error_msg}```"
                    })
                    st.error("AI API call failed. See logs.")
                    print("AI API Error:", error_msg)
