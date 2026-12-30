package demo;

import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;

final class CalculatorTest {
    @Test
    void multipliesTwoNumbers() {
        assertEquals(12, new Calculator().multiply(3, 4));
    }
}
