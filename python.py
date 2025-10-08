import streamlit as st
import pandas as pd
import google.generativeai as genai
from google.generativeai.errors import GoogleAPICallError

# --- Cấu hình Trang Streamlit ---
st.set_page_config(
    page_title="App Phân Tích Báo Cáo Tài Chính",
    layout="wide"
)

st.title("Ứng dụng Phân Tích Báo Cáo Tài Chính 📊")

# --- Hàm tính toán chính (Sử dụng Caching để Tối ưu hiệu suất) ---
@st.cache_data
def process_financial_data(df):
    """Thực hiện các phép tính Tăng trưởng và Tỷ trọng."""
    
    # Đảm bảo các giá trị là số để tính toán
    numeric_cols = ['Năm trước', 'Năm sau']
    for col in numeric_cols:
        df[col] = pd.to_numeric(df[col], errors='coerce').fillna(0)
    
    # 1. Tính Tốc độ Tăng trưởng
    # Dùng .replace(0, 1e-9) cho Series Pandas để tránh lỗi chia cho 0
    df['Tốc độ tăng trưởng (%)'] = (
        (df['Năm sau'] - df['Năm trước']) / df['Năm trước'].replace(0, 1e-9)
    ) * 100

    # 2. Tính Tỷ trọng theo Tổng Tài sản
    # Lọc chỉ tiêu "TỔNG CỘNG TÀI SẢN"
    tong_tai_san_row = df[df['Chỉ tiêu'].str.contains('TỔNG CỘNG TÀI SẢN', case=False, na=False)]
    
    if tong_tai_san_row.empty:
        raise ValueError("Không tìm thấy chỉ tiêu 'TỔNG CỘNG TÀI SẢN'. Vui lòng kiểm tra lại file Excel.")

    tong_tai_san_N_1 = tong_tai_san_row['Năm trước'].iloc[0]
    tong_tai_san_N = tong_tai_san_row['Năm sau'].iloc[0]
    
    divisor_N_1 = tong_tai_san_N_1 if tong_tai_san_N_1 != 0 else 1e-9
    divisor_N = tong_tai_san_N if tong_tai_san_N != 0 else 1e-9

    # Tính tỷ trọng với mẫu số đã được xử lý
    df['Tỷ trọng Năm trước (%)'] = (df['Năm trước'] / divisor_N_1) * 100
    df['Tỷ trọng Năm sau (%)'] = (df['Năm sau'] / divisor_N) * 100
    
    return df

# --- Hàm gọi API Gemini cho phân tích ban đầu ---
def get_ai_analysis(data_for_ai, api_key):
    """Gửi dữ liệu phân tích đến Gemini API và nhận nhận xét."""
    try:
        genai.configure(api_key=api_key)
        model = genai.GenerativeModel('gemini-1.5-flash-latest')

        prompt = f"""
        Bạn là một chuyên gia phân tích tài chính chuyên nghiệp. Dựa trên các chỉ số tài chính sau, hãy đưa ra một nhận xét khách quan, ngắn gọn (khoảng 3-4 đoạn) về tình hình tài chính của doanh nghiệp. Đánh giá tập trung vào tốc độ tăng trưởng, thay đổi cơ cấu tài sản và khả năng thanh toán hiện hành.
        
        Dữ liệu thô và chỉ số:
        {data_for_ai}
        """

        response = model.generate_content(prompt)
        return response.text

    except GoogleAPICallError as e:
        return f"Lỗi gọi Gemini API: Vui lòng kiểm tra Khóa API hoặc giới hạn sử dụng. Chi tiết lỗi: {e}"
    except Exception as e:
        return f"Đã xảy ra lỗi không xác định: {e}"

# --- Hàm gọi API Gemini cho Chat ---
def get_gemini_chat_response(chat_history, api_key):
    """Gửi lịch sử trò chuyện đến Gemini API và nhận phản hồi."""
    try:
        genai.configure(api_key=api_key)
        model = genai.GenerativeModel('gemini-1.5-flash-latest')

        # API sẽ nhận toàn bộ lịch sử để có ngữ cảnh cho cuộc trò chuyện
        response = model.generate_content(
            contents=chat_history 
        )
        return response.text

    except GoogleAPICallError as e:
        return f"Lỗi gọi Gemini API: Vui lòng kiểm tra Khóa API hoặc giới hạn sử dụng. Chi tiết lỗi: {e}"
    except Exception as e:
        return f"Đã xảy ra lỗi không xác định: {e}"


# --- Chức năng 1: Tải File ---
uploaded_file = st.file_uploader(
    "1. Tải file Excel Báo cáo Tài chính (Chỉ tiêu | Năm trước | Năm sau)",
    type=['xlsx', 'xls']
)

if uploaded_file is not None:
    try:
        df_raw = pd.read_excel(uploaded_file)
        
        # (CẢI TIẾN) Thêm bước kiểm tra số lượng cột để đảm bảo file hợp lệ
        if len(df_raw.columns) != 3:
            st.error(f"Lỗi: File Excel phải có đúng 3 cột theo thứ tự: 'Chỉ tiêu', 'Năm trước', 'Năm sau'. File của bạn có {len(df_raw.columns)} cột.")
            st.stop() # Dừng thực thi nếu file không hợp lệ

        df_raw.columns = ['Chỉ tiêu', 'Năm trước', 'Năm sau']
        df_processed = process_financial_data(df_raw.copy())
        
        st.session_state.df_processed = df_processed

        if df_processed is not None:
            # --- Chức năng 2 & 3: Hiển thị Kết quả ---
            st.subheader("2. Tốc độ Tăng trưởng & 3. Tỷ trọng Cơ cấu Tài sản")
            st.dataframe(df_processed.style.format({
                'Năm trước': '{:,.0f}', 'Năm sau': '{:,.0f}',
                'Tốc độ tăng trưởng (%)': '{:.2f}%',
                'Tỷ trọng Năm trước (%)': '{:.2f}%', 'Tỷ trọng Năm sau (%)': '{:.2f}%'
            }), use_container_width=True)
            
            # --- Chức năng 4: Tính Chỉ số Tài chính ---
            st.subheader("4. Các Chỉ số Tài chính Cơ bản")
            
            try:
                tsnh_n = df_processed[df_processed['Chỉ tiêu'].str.contains('TÀI SẢN NGẮN HẠN', case=False, na=False)]['Năm sau'].iloc[0]
                tsnh_n_1 = df_processed[df_processed['Chỉ tiêu'].str.contains('TÀI SẢN NGẮN HẠN', case=False, na=False)]['Năm trước'].iloc[0]
                no_ngan_han_N = df_processed[df_processed['Chỉ tiêu'].str.contains('NỢ NGẮN HẠN', case=False, na=False)]['Năm sau'].iloc[0]  
                no_ngan_han_N_1 = df_processed[df_processed['Chỉ tiêu'].str.contains('NỢ NGẮN HẠN', case=False, na=False)]['Năm trước'].iloc[0]

                thanh_toan_hien_hanh_N = tsnh_n / no_ngan_han_N if no_ngan_han_N != 0 else 0
                thanh_toan_hien_hanh_N_1 = tsnh_n_1 / no_ngan_han_N_1 if no_ngan_han_N_1 != 0 else 0
                
                col1, col2 = st.columns(2)
                with col1:
                    st.metric("Chỉ số Thanh toán Hiện hành (Năm trước)", f"{thanh_toan_hien_hanh_N_1:.2f} lần")
                with col2:
                    st.metric("Chỉ số Thanh toán Hiện hành (Năm sau)", f"{thanh_toan_hien_hanh_N:.2f} lần", f"{thanh_toan_hien_hanh_N - thanh_toan_hien_hanh_N_1:.2f}")
                    
            except IndexError:
                 st.warning("Thiếu chỉ tiêu 'TÀI SẢN NGẮN HẠN' hoặc 'NỢ NGẮN HẠN' để tính chỉ số.")
                 thanh_toan_hien_hanh_N = "N/A" 
                 thanh_toan_hien_hanh_N_1 = "N/A"
            
            # --- Chức năng 5: Nhận xét AI ---
            st.subheader("5. Nhận xét Tình hình Tài chính (AI)")
            
            data_for_ai_df = df_processed[df_processed['Chỉ tiêu'].str.contains('TÀI SẢN NGẮN HẠN', case=False, na=False)]
            growth_rate_value = data_for_ai_df['Tốc độ tăng trưởng (%)'].iloc[0] if not data_for_ai_df.empty else "N/A"

            data_for_ai = pd.DataFrame({
                'Chỉ tiêu': ['Toàn bộ Bảng phân tích', 'Tăng trưởng Tài sản ngắn hạn (%)', 'Thanh toán hiện hành (N-1)', 'Thanh toán hiện hành (N)'],
                'Giá trị': [df_processed.to_markdown(index=False), f"{growth_rate_value:.2f}%" if isinstance(growth_rate_value, (int, float)) else "N/A", f"{thanh_toan_hien_hanh_N_1}", f"{thanh_toan_hien_hanh_N}"]
            }).to_markdown(index=False) 

            if st.button("Yêu cầu AI Phân tích"):
                api_key = st.secrets.get("GEMINI_API_KEY") 
                if api_key:
                    with st.spinner('Đang gửi dữ liệu và chờ Gemini phân tích...'):
                        ai_result = get_ai_analysis(data_for_ai, api_key)
                        st.markdown("**Kết quả Phân tích từ Gemini AI:**")
                        st.info(ai_result)
                else:
                    st.error("Lỗi: Không tìm thấy Khóa API. Vui lòng cấu hình Khóa 'GEMINI_API_KEY' trong Streamlit Secrets.")
            
            # (CẢI TIẾN) Khởi tạo lại lịch sử chat với context mới khi có file mới
            initial_context = f"Dưới đây là dữ liệu từ bảng phân tích tài chính đã được xử lý:\n\n{st.session_state.df_processed.to_markdown(index=False)}\n\nHãy dựa vào dữ liệu này để trả lời các câu hỏi sau một cách ngắn gọn và chính xác."
            st.session_state.gemini_chat_history = [
                {"role": "user", "content": initial_context},
                {"role": "assistant", "content": "Đã hiểu. Tôi đã sẵn sàng phân tích dữ liệu bạn cung cấp. Bạn muốn hỏi gì?"}
            ]

    except ValueError as ve:
        st.error(f"Lỗi xử lý dữ liệu: {ve}")
    except Exception as e:
        st.error(f"Có lỗi xảy ra khi đọc hoặc xử lý file: {e}. Vui lòng kiểm tra định dạng file.")

else:
    st.info("Vui lòng tải lên file Excel để bắt đầu phân tích.")

# --- Chức năng 6: Trò chuyện tương tác với Gemini AI ---
st.divider()
st.subheader("6. Trò chuyện với Gemini AI")

if "gemini_chat_history" not in st.session_state:
    st.session_state.gemini_chat_history = []

# Hiển thị các tin nhắn (bỏ qua tin nhắn context đầu tiên của user)
for i, message in enumerate(st.session_state.gemini_chat_history):
    if i == 0: continue # Bỏ qua context system
    with st.chat_message(message["role"]):
        st.markdown(message["content"])

api_key_chat = st.secrets.get("GEMINI_API_KEY")

if uploaded_file and not api_key_chat:
    st.warning("Bạn đã tải file nhưng chưa cấu hình API Key cho chat. Vui lòng cấu hình `GEMINI_API_KEY` trong Secrets để bật tính năng này.")
elif not uploaded_file:
    pass # Không hiển thị gì nếu chưa tải file
else:
    if user_prompt := st.chat_input("Đặt câu hỏi về dữ liệu đã tải..."):
        st.session_state.gemini_chat_history.append({"role": "user", "content": user_prompt})
        with st.chat_message("user"):
            st.markdown(user_prompt)

        history_for_api = [{"role": "model" if msg["role"] == "assistant" else "user", "parts": [msg["content"]]} for msg in st.session_state.gemini_chat_history]
        
        with st.chat_message("assistant"):
            with st.spinner("Gemini đang suy nghĩ..."):
                ai_response = get_gemini_chat_response(history_for_api, api_key_chat)
                st.markdown(ai_response)
        
        st.session_state.gemini_chat_history.append({"role": "assistant", "content": ai_response})

