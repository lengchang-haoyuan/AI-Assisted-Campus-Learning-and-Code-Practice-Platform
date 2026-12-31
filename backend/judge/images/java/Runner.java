import java.io.PrintStream;
import java.nio.charset.StandardCharsets;
import java.util.Arrays;
import java.util.Base64;

public final class Runner {
    private static int[] numbers(String input) {
        if (input.isEmpty()) return new int[0];
        return Arrays.stream(input.split(",")).mapToInt(Integer::parseInt).toArray();
    }

    private static String decode(String input) {
        return new String(Base64.getDecoder().decode(input), StandardCharsets.UTF_8);
    }

    public static void main(String[] args) {
        PrintStream result = System.out;
        System.setOut(System.err);
        String[] fields = args[0].split("\t", -1);
        String input = decode(fields[1]);
        try {
            Class<?> solution = Class.forName("Solution");
            Object value = switch (fields[0]) {
                case "Solution.leap" -> (boolean) solution.getMethod("leap", int.class)
                    .invoke(null, Integer.parseInt(input));
                case "Solution.mask", "Solution.normalize" -> (String) solution
                    .getMethod(fields[0].substring(9), String.class).invoke(null, input);
                case "Solution.below" -> (int[]) solution.getMethod("below", int[].class, int.class)
                    .invoke(null, numbers(input), Integer.parseInt(decode(fields[2])));
                case "Solution.trimTotal" -> (long) solution.getMethod("trimTotal", int[].class)
                    .invoke(null, numbers(input));
                default -> throw new IllegalArgumentException();
            };
            if (value instanceof String text) {
                result.print('"');
                for (int i = 0; i < text.length(); i++) result.printf("\\u%04x", (int) text.charAt(i));
                result.println('"');
            } else if (value instanceof int[] array) {
                result.println(Arrays.toString(array));
            } else {
                result.println(value);
            }
        } catch (Throwable error) {
            System.exit(error instanceof OutOfMemoryError || error.getCause() instanceof OutOfMemoryError ? 21 : 22);
        }
    }
}
