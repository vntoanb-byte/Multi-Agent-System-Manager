# test_api.py
from google import genai
from tab.config import GEMINI_API_KEY

print("⏳ 1. Đang kiểm tra Key trong file config...")
print(f"-> Key của bạn là: {GEMINI_API_KEY[:10]}...")

try:
    print("\n⏳ 2. Đang kết nối bằng thư viện google-genai mới (Model: gemini-2.5-flash)...")
    # Khởi tạo client theo chuẩn mới của Google
    client = genai.Client(api_key=GEMINI_API_KEY)
    
    response = client.models.generate_content(
        model='gemini-2.5-flash',
        contents='Chào bạn, trả lời bằng 1 từ duy nhất để test kết nối: Ok',
    )
    
    print("\n✅ KẾT QUẢ: KẾT NỐI THÀNH CÔNG RỒI!")
    print(f"-> AI phản hồi: {response.text.strip()}")

except Exception as e:
    print("\n❌ KẾT QUẢ: VẪN BỊ LỖI API!")
    print(f"-> Chi tiết lỗi thực tế từ Google: {str(e)}")