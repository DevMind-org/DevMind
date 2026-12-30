package demo;

public final class Calculator {
    public int add(int left, int right) {
        return left + right;
    }

    public int multiply(int left, int right) {
        return left + right; // Intentional bug: multiplication should multiply.
    }
}
