# math_operations.py

def add(num1: float, num2: float) -> float:
    """
    Thực hiện phép cộng hai số.

    Args:
        num1 (float): Số hạng thứ nhất.
        num2 (float): Số hạng thứ hai.

    Returns:
        float: Tổng của num1 và num2.
    """
    return num1 + num2

def subtract(num1: float, num2: float) -> float:
    """
    Thực hiện phép trừ hai số.

    Args:
        num1 (float): Số bị trừ.
        num2 (float): Số trừ.

    Returns:
        float: Hiệu của num1 và num2.
    """
    return num1 - num2

def multiply(num1: float, num2: float) -> float:
    """
    Thực hiện phép nhân hai số.

    Args:
        num1 (float): Thừa số thứ nhất.
        num2 (float): Thừa số thứ hai.

    Returns:
        float: Tích của num1 và num2.
    """
    return num1 * num2

def divide(num1: float, num2: float) -> float:
    """
    Thực hiện phép chia hai số.

    Args:
        num1 (float): Số bị chia.
        num2 (float): Số chia.

    Returns:
        float: Thương của num1 chia cho num2.

    Raises:
        ValueError: Nếu số chia (num2) là 0.
    """
    if num2 == 0:
        raise ValueError("Cannot divide by zero.")
    return num1 / num2

# Ví dụ sử dụng các hàm (chỉ chạy khi file được thực thi trực tiếp)
if __name__ == "__main__":
    print("--- Kiểm tra các phép toán cơ bản ---")

    # Phép cộng
    print(f"10 + 5 = {add(10, 5)}")
    print(f"3.14 + 2.71 = {add(3.14, 2.71)}")

    # Phép trừ
    print(f"100 - 20 = {subtract(100, 20)}")
    print(f"5.5 - 10.0 = {subtract(5.5, 10.0)}")

    # Phép nhân
    print(f"7 * 8 = {multiply(7, 8)}")
    print(f"2.5 * 4 = {multiply(2.5, 4)}")

    # Phép chia
    print(f"10 / 2 = {divide(10, 2)}")
    print(f"7 / 3 = {divide(7, 3)}")

    # Xử lý trường hợp chia cho 0
    try:
        print(f"10 / 0 = {divide(10, 0)}")
    except ValueError as e:
        print(f"Lỗi khi chia 10 cho 0: {e}")

    try:
        print(f"0 / 0 = {divide(0, 0)}")
    except ValueError as e:
        print(f"Lỗi khi chia 0 cho 0: {e}")

    print("--- Kết thúc kiểm tra ---")