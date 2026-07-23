# File: math_operations.py

def add(num1: float, num2: float) -> float:
    """
    Performs addition of two numbers.

    Args:
        num1 (float): The first number.
        num2 (float): The second number.

    Returns:
        float: The sum of num1 and num2.
    """
    return num1 + num2

def subtract(num1: float, num2: float) -> float:
    """
    Performs subtraction of two numbers.

    Args:
        num1 (float): The first number (minuend).
        num2 (float): The second number (subtrahend).

    Returns:
        float: The difference between num1 and num2.
    """
    return num1 - num2

def multiply(num1: float, num2: float) -> float:
    """
    Performs multiplication of two numbers.

    Args:
        num1 (float): The first number.
        num2 (float): The second number.

    Returns:
        float: The product of num1 and num2.
    """
    return num1 * num2

def divide(num1: float, num2: float):
    """
    Performs division of two numbers. Handles division by zero.

    Args:
        num1 (float): The numerator (dividend).
        num2 (float): The denominator (divisor).

    Returns:
        float or str: The quotient of num1 and num2, or an error message
                      if division by zero is attempted.
    """
    if num2 == 0:
        return "Error: Cannot divide by zero."
    return num1 / num2

# Example usage (for testing purposes, not part of the main module's public interface)
if __name__ == "__main__":
    print(f"5 + 3 = {add(5, 3)}")
    print(f"10.5 - 2 = {subtract(10.5, 2)}")
    print(f"4 * 6.2 = {multiply(4, 6.2)}")
    print(f"15 / 3 = {divide(15, 3)}")
    print(f"7 / 2.5 = {divide(7, 2.5)}")
    print(f"10 / 0 = {divide(10, 0)}")
    print(f"0 / 5 = {divide(0, 5)}")