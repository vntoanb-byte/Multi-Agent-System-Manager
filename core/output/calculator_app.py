# calculator_app.py

import sys

# Giả định rằng file math_operations.py nằm cùng cấp với calculator_app.py
# và chứa các hàm add, subtract, multiply, divide.
# Ví dụ nội dung của math_operations.py:
#
# # math_operations.py
# def add(a, b):
#     return a + b
#
# def subtract(a, b):
#     return a - b
#
# def multiply(a, b):
#     return a * b
#
# def divide(a, b):
#     if b == 0:
#         raise ZeroDivisionError("Cannot divide by zero")
#     return a / b
#
try:
    from math_operations import add, subtract, multiply, divide
except ImportError:
    print("Lỗi: Không tìm thấy file 'math_operations.py'.")
    print("Vui lòng đảm bảo 'math_operations.py' nằm cùng thư mục với 'calculator_app.py'.")
    sys.exit(1)

def main():
    """
    Hàm chính của ứng dụng máy tính CLI.
    Đọc đầu vào từ người dùng, thực hiện tính toán và hiển thị kết quả.
    """
    print("Chào mừng đến với Máy tính CLI!")
    print("Nhập biểu thức theo định dạng 'số_1 phép_toán số_2' (ví dụ: '5 + 3').")
    print("Các phép toán được hỗ trợ: +, -, *, /")
    print("Nhập 'thoát' để đóng ứng dụng.")

    while True:
        user_input = input("\nNhập biểu thức: ").strip()

        if user_input.lower() == 'thoát':
            print("Tạm biệt!")
            break

        parts = user_input.split()

        # Xử lý lỗi: Định dạng biểu thức sai
        if len(parts) != 3:
            print("Lỗi: Định dạng đầu vào không hợp lệ. Vui lòng nhập theo định dạng 'số_1 phép_toán số_2' (ví dụ: '5 + 3').")
            continue

        num1_str, operator, num2_str = parts

        try:
            num1 = float(num1_str)
            num2 = float(num2_str)
        except ValueError:
            # Xử lý lỗi: Đầu vào không phải số
            print("Lỗi: Đầu vào không hợp lệ. Vui lòng đảm bảo các toán hạng là số.")
            continue

        result = None
        error_message = None

        try:
            if operator == '+':
                result = add(num1, num2)
            elif operator == '-':
                result = subtract(num1, num2)
            elif operator == '*':
                result = multiply(num1, num2)
            elif operator == '/':
                result = divide(num1, num2)
            else:
                # Xử lý lỗi: Phép toán không hợp lệ
                error_message = "Lỗi: Phép toán không hợp lệ. Chỉ hỗ trợ +, -, *, /."
        except ZeroDivisionError:
            # Xử lý lỗi: Chia cho 0
            error_message = "Lỗi: Không thể chia cho 0."
        except Exception as e:
            # Xử lý các lỗi không mong muốn khác
            error_message = f"Lỗi không xác định: {e}"

        if error_message:
            print(error_message)
        elif result is not None:
            # Định dạng kết quả: hiển thị số nguyên nếu không có phần thập phân
            if result == int(result):
                print(f"Kết quả: {int(result)}")
            else:
                print(f"Kết quả: {result}")

if __name__ == "__main__":
    main()