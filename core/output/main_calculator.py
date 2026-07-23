# main_calculator.py

from calculator_operations import add, subtract, multiply, divide

def get_valid_number(prompt: str) -> float:
    """
    Yêu cầu người dùng nhập một số và xác thực đầu vào.
    Sẽ nhắc lại cho đến khi nhận được một số hợp lệ (float hoặc int).
    """
    while True:
        try:
            num_str = input(prompt)
            return float(num_str)
        except ValueError:
            print("Lỗi: Đầu vào không phải là số hợp lệ. Vui lòng nhập lại.")

def get_valid_operator(prompt: str) -> str:
    """
    Yêu cầu người dùng nhập một phép toán và xác thực đầu vào.
    Sẽ nhắc lại cho đến khi nhận được một phép toán hợp lệ (+, -, *, /).
    """
    valid_operators = ['+', '-', '*', '/']
    while True:
        operator = input(prompt)
        if operator in valid_operators:
            return operator
        else:
            print("Lỗi: Phép toán không hợp lệ. Vui lòng chọn +, -, *, hoặc /.")

def main():
    """
    Hàm chính điều khiển luồng ứng dụng máy tính console.
    Xử lý tương tác người dùng, gọi các phép toán và quản lý lỗi.
    """
    print("Chào mừng bạn đến với ứng dụng máy tính console!")

    while True:
        # 1. Yêu cầu nhập số thứ nhất và xác thực
        num1 = get_valid_number("Nhập số thứ nhất: ")

        # 2. Yêu cầu nhập phép toán và xác thực
        operator = get_valid_operator("Nhập phép toán (+, -, *, /): ")

        # 3. Yêu cầu nhập số thứ hai và xác thực
        num2 = get_valid_number("Nhập số thứ hai: ")

        result = None
        error_occurred = False

        # 4. Gọi hàm toán học thích hợp và xử lý lỗi
        try:
            if operator == '+':
                result = add(num1, num2)
            elif operator == '-':
                result = subtract(num1, num2)
            elif operator == '*':
                result = multiply(num1, num2)
            elif operator == '/':
                result = divide(num1, num2) # Hàm divide sẽ raise ZeroDivisionError nếu num2 == 0
        except ZeroDivisionError as e:
            # Bắt lỗi chia cho 0 từ hàm divide
            print(e) # In ra thông báo lỗi đã được raise từ hàm divide
            error_occurred = True
        except Exception as e:
            # Bắt các lỗi không mong muốn khác
            print(f"Đã xảy ra lỗi không mong muốn: {e}")
            error_occurred = True

        # 5. Hiển thị kết quả hoặc thông báo lỗi
        if not error_occurred:
            print(f"Kết quả: {result}")

        # 6. Hỏi người dùng có muốn tiếp tục hay không
        continue_choice = input("Bạn có muốn thực hiện phép tính khác không? (y/n): ").lower()
        if continue_choice != 'y':
            print("Cảm ơn bạn đã sử dụng máy tính. Tạm biệt!")
            break

if __name__ == "__main__":
    main()