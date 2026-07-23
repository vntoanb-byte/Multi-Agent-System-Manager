# calculator_app.py

# File này triển khai ứng dụng máy tính dòng lệnh chính.
# Nó phụ thuộc vào file 'math_operations.py' để thực hiện các phép toán số học.
# Vui lòng đảm bảo 'math_operations.py' nằm cùng thư mục với file này.

try:
    # Import các hàm xử lý phép toán từ math_operations.py
    # Giả định math_operations.py chứa các hàm: add, subtract, multiply, divide
    from math_operations import add, subtract, multiply, divide
except ImportError:
    print("Lỗi: Không tìm thấy file 'math_operations.py'.")
    print("Vui lòng đảm bảo file này tồn tại trong cùng thư mục và chứa các hàm add, subtract, multiply, divide.")
    exit(1) # Thoát ứng dụng nếu không tìm thấy dependency

def main():
    """
    Chức năng chính của ứng dụng máy tính dòng lệnh.
    Yêu cầu người dùng nhập một phép tính, xử lý các lỗi đầu vào/phép toán không hợp lệ
    và hiển thị kết quả hoặc thông báo lỗi.
    """
    print("Chào mừng đến với ứng dụng máy tính CLI!")
    print("Vui lòng nhập phép tính theo định dạng: 'số_1 phép_toán số_2' (ví dụ: 10 + 5)")
    print("Các phép toán được hỗ trợ: +, -, *, /")

    user_input = input("\nNhập phép tính: ").strip()

    # 1. Phân tích đầu vào
    parts = user_input.split()

    # 1.1. Xử lý Lỗi Định dạng đầu vào không đúng
    if len(parts) != 3:
        print("Lỗi: Định dạng đầu vào không đúng. Vui lòng nhập theo định dạng: 'số_1 phép_toán số_2'.")
        return # Kết thúc ứng dụng sau khi hiển thị lỗi

    num1_str, operator, num2_str = parts[0], parts[1], parts[2]

    # 1.2. Xử lý Lỗi Nhập liệu không phải số
    try:
        num1 = float(num1_str)
        num2 = float(num2_str)
    except ValueError:
        print("Lỗi: Đầu vào không hợp lệ. Vui lòng nhập số cho các toán hạng.")
        return # Kết thúc ứng dụng sau khi hiển thị lỗi

    result = None
    error_message = None

    # 1.3. Thực hiện phép toán và xử lý Lỗi Phép toán không hợp lệ
    if operator == '+':
        result = add(num1, num2)
    elif operator == '-':
        result = subtract(num1, num2)
    elif operator == '*':
        result = multiply(num1, num2)
    elif operator == '/':
        # 1.4. Xử lý Lỗi Chia cho 0
        if num2 == 0:
            error_message = "Lỗi: Không thể chia cho 0."
        else:
            result = divide(num1, num2)
    else:
        error_message = "Lỗi: Phép toán không hợp lệ. Các phép toán được hỗ trợ: +, -, *, /."

    # Hiển thị kết quả hoặc thông báo lỗi
    if error_message:
        print(error_message)
    elif result is not None:
        # Hiển thị kết quả với độ chính xác mặc định của float
        print(f"Kết quả: {result}")

if __name__ == "__main__":
    main()