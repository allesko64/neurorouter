from __future__ import annotations

from bench.schema import QueryRow


TRICKY_MATH: list[tuple[str, str, str]] = [
    (
        "math-01",
        "A tank is 3/4 full. After removing 20 liters it is 2/3 full. What is the tank's capacity in liters? Put the final number after ####.",
        "240",
    ),
    (
        "math-02",
        "Alice is twice as old as Bob was when Alice was as old as Bob is now. If Bob is 18, how old is Alice? ####",
        "24",
    ),
    (
        "math-03",
        "A clock gains 2 minutes per real hour. It is correct at noon. After 6 real hours, how many minutes past noon does the fast clock show? ####",
        "372",
    ),
    (
        "math-04",
        "The average of 5 numbers is 12. A sixth number 18 is added. What is the new average? ####",
        "13",
    ),
    (
        "math-05",
        "A shop gives 20% off, then an additional 10% off the discounted price. What is the single equivalent discount percent? ####",
        "28",
    ),
    (
        "math-06",
        "Train A leaves at 60 km/h. Train B leaves 30 minutes later at 90 km/h on the same route. How many minutes after A left does B catch A? ####",
        "90",
    ),
    (
        "math-07",
        "A rectangle's length is 3 more than twice its width. Perimeter is 54. What is the area? ####",
        "162",
    ),
    (
        "math-08",
        "If 3x + 2 = 2x + 9, what is x? ####",
        "7",
    ),
    (
        "math-09",
        "Compound interest: $1000 at 10% per year compounded annually for 2 years. Final amount in dollars (integer)? ####",
        "1210",
    ),
    (
        "math-10",
        "A mixture is 30% acid. How many liters of water must be added to 20 liters of mixture to make it 20% acid? ####",
        "10",
    ),
    (
        "math-11",
        "Sum of three consecutive even integers is 54. What is the largest? ####",
        "20",
    ),
    (
        "math-12",
        "A car travels 120 km at 40 km/h and returns at 60 km/h. What is the average speed for the round trip in km/h? ####",
        "48",
    ),
    (
        "math-13",
        "Solve for n: 2^n = 128. ####",
        "7",
    ),
    (
        "math-14",
        "Probability of rolling a sum of 7 with two fair dice (as a reduced fraction a/b). Report as decimal to 3 places instead: ####",
        "0.167",
    ),
    (
        "math-15",
        "Work rate: A finishes a job in 6 hours, B in 3 hours. Working together, how many hours to finish? ####",
        "2",
    ),
    (
        "math-16",
        "A number increased by 25% becomes 80. What was the original number? ####",
        "64",
    ),
    (
        "math-17",
        "Find the LCM of 12 and 18. ####",
        "36",
    ),
    (
        "math-18",
        "A ladder 13m leans on a wall; base is 5m from the wall. How high up the wall does it reach? ####",
        "12",
    ),
    (
        "math-19",
        "Sequence: 3, 6, 12, 24, ... What is the 7th term? ####",
        "192",
    ),
    (
        "math-20",
        "A bag has 4 red and 6 blue balls. Probability both drawn (without replacement) are red, as percent rounded to nearest integer? ####",
        "13",
    ),
    (
        "math-21",
        "If f(x)=2x+3 and g(x)=x^2, what is g(f(2))? ####",
        "49",
    ),
    (
        "math-22",
        "A cube's surface area is 150. What is the edge length? ####",
        "5",
    ),
    (
        "math-23",
        "Split $100 into two parts so that 10% of the first equals 15% of the second. What is the larger part? ####",
        "60",
    ),
    (
        "math-24",
        "A boat goes 24 km downstream in 2 hours and returns in 3 hours. Speed of the current in km/h? ####",
        "2",
    ),
    (
        "math-25",
        "How many distinct permutations of the letters in 'BOOK'? ####",
        "12",
    ),
    (
        "math-26",
        "Matrix [[1,2],[3,4]] determinant? ####",
        "-2",
    ),
    (
        "math-27",
        "Geometric mean of 4 and 9? ####",
        "6",
    ),
    (
        "math-28",
        "An AP has first term 5 and common difference 3. What is the 10th term? ####",
        "32",
    ),
    (
        "math-29",
        "Convert 0.125 to a fraction in lowest terms; report numerator+denominator as a single integer (e.g. 1/8 → 9). ####",
        "9",
    ),
    (
        "math-30",
        "A and B together have 50 coins. A has 12 more than B. How many does A have? ####",
        "31",
    ),
]

CODE_ITEMS: list[tuple[str, str, str]] = [
    (
        "code-01",
        "What does this print?\n```\nx=[1,2,3]\nprint(x[-1])\n```\nReply with the output only after ####.",
        "3",
    ),
    (
        "code-02",
        "Time complexity of binary search on a sorted array of n elements (Big-O like O(log n)). Put the big-O expression after ####.",
        "O(log n)",
    ),
    (
        "code-03",
        "In Python, what is the result of `bool([])`? Answer True or False after ####.",
        "False",
    ),
    (
        "code-04",
        "What is the output?\n```\nprint(2**3**2)\n```\n(Python associativity.) ####",
        "512",
    ),
    (
        "code-05",
        "SQL: which clause filters groups after aggregation?\nA) WHERE\nB) HAVING\nC) ORDER BY\nD) FROM\nReply with the letter.",
        "B",
    ),
    (
        "code-06",
        "What data structure does BFS typically use?\nA) Stack\nB) Queue\nC) Heap only\nD) Union-Find\nLetter only.",
        "B",
    ),
    (
        "code-07",
        "Stable sort among these?\nA) QuickSort (typical)\nB) HeapSort (typical)\nC) MergeSort\nD) Selection sort\nLetter.",
        "C",
    ),
    (
        "code-08",
        "Python: `a={1,2,3}; b={2,3,4}; print(len(a&b))` → ####",
        "2",
    ),
    (
        "code-09",
        "HTTP method that is idempotent and used to replace a resource?\nA) POST\nB) PUT\nC) PATCH only\nD) CONNECT\nLetter.",
        "B",
    ),
    (
        "code-10",
        "What does Git command `git stash` do at a high level? One short sentence; gold cue: saves.",
        "saves",
    ),
    (
        "code-11",
        "Null pointer / None risk: in Python `x=None; print(x or 5)` prints? ####",
        "5",
    ),
    (
        "code-12",
        "Big-O of inserting at the beginning of a Python list of n elements (typical). #### as O(...)",
        "O(n)",
    ),
    (
        "code-13",
        "Which normal form removes transitive dependencies?\nA) 1NF\nB) 2NF\nC) 3NF\nD) 0NF\nLetter.",
        "C",
    ),
    (
        "code-14",
        "Mutex vs semaphore: which typically allows a count > 1?\nA) Mutex\nB) Semaphore\nC) Both identical\nD) Neither\nLetter.",
        "B",
    ),
    (
        "code-15",
        "Regex `^[0-9]+$` matches which?\nA) abc\nB) 12a\nC) 42\nD) empty string\nLetter.",
        "C",
    ),
    (
        "code-16",
        "Output of:\n```\ndef f(a, L=[]):\n    L.append(a)\n    return L\nprint(f(1), f(2))\n```\nPython default-arg gotcha. Last list printed length? ####",
        "2",
    ),
    (
        "code-17",
        "ACID: the 'I' stands for?\nA) Indexing\nB) Isolation\nC) Integration\nD) Inversion\nLetter.",
        "B",
    ),
    (
        "code-18",
        "In TCP/IP, which layer does IP belong to?\nA) Application\nB) Transport\nC) Network/Internet\nD) Physical only\nLetter.",
        "C",
    ),
    (
        "code-19",
        "JavaScript: `typeof null` evaluates to?\nA) null\nB) object\nC) undefined\nD) number\nLetter.",
        "B",
    ),
    (
        "code-20",
        "Dijkstra's algorithm fails with?\nA) Positive weights\nB) Negative edge weights\nC) Undirected graphs\nD) Dense graphs only\nLetter.",
        "B",
    ),
    (
        "code-21",
        "CAP theorem: pick two of Consistency, Availability, Partition tolerance. In a network partition, a CP system chooses? Reply C or A.",
        "C",
    ),
    (
        "code-22",
        "What is `2 << 2` in integer arithmetic? ####",
        "8",
    ),
    (
        "code-23",
        "Deadlock requires four conditions; which is NOT one?\nA) Mutual exclusion\nB) Hold and wait\nC) Preemption always allowed\nD) Circular wait\nLetter.",
        "C",
    ),
    (
        "code-24",
        "Python GIL primarily affects?\nA) Multiprocessing\nB) CPU-bound threads\nC) Disk only\nD) GPU only\nLetter.",
        "B",
    ),
    (
        "code-25",
        "REST: which status means created?\nA) 200\nB) 201\nC) 204\nD) 304\nLetter.",
        "B",
    ),
]

REASONING: list[tuple[str, str, str]] = [
    (
        "reason-01",
        "All roses are flowers. Some flowers fade quickly. Therefore some roses fade quickly. Is this valid?\nA) Yes\nB) No\nLetter.",
        "B",
    ),
    (
        "reason-02",
        "You have 3 boxes: one apples, one oranges, one mixed (labeled all wrong). You pick one fruit from the box labeled 'apples+oranges' and it's an apple. What is in the box labeled 'oranges'?\nA) apples\nB) oranges\nC) mixed\nLetter.",
        "A",
    ),
    (
        "reason-03",
        "If today is Thursday, what day will it be 100 days from now?\nA) Sunday\nB) Monday\nC) Friday\nD) Saturday\nLetter. (100 mod 7 = 2)",
        "F",
    ),
]


REASONING[2] = (
    "reason-03",
    "If today is Thursday, what day will it be 100 days from now?\nA) Sunday\nB) Monday\nC) Friday\nD) Saturday\nReply with the letter.",
    "D",
)

REASONING += [
    (
        "reason-04",
        "A bat and ball cost $1.10. The bat costs $1 more than the ball. How much does the ball cost in cents? ####",
        "5",
    ),
    (
        "reason-05",
        "There are 5 houses in a row. Clue style: The green house is immediately right of the ivory. If ivory is #2, green is #? ####",
        "3",
    ),
    (
        "reason-06",
        "Machines A and B produce widgets. A is twice as fast as B. Together they make 90/hour. Widgets/hour for A? ####",
        "60",
    ),
    (
        "reason-07",
        "Truth-tellers always tell truth, liars always lie. A says 'B is a liar'. B says 'A and I are opposite types'. What is A?\nA) Truth\nB) Liar\nLetter.",
        "A",
    ),
    (
        "reason-08",
        "Which is heavier: a kilogram of feathers or a kilogram of steel?\nA) Feathers\nB) Steel\nC) Same\nLetter.",
        "C",
    ),
    (
        "reason-09",
        "A farmer has 17 sheep. All but 9 die. How many are left? ####",
        "9",
    ),
    (
        "reason-10",
        "If 5 machines make 5 widgets in 5 minutes, how long for 100 machines to make 100 widgets (minutes)? ####",
        "5",
    ),
    (
        "reason-11",
        "Pond lily doubles daily and covers the pond on day 48. On which day was it half covered? ####",
        "47",
    ),
    (
        "reason-12",
        "You need to measure exactly 4 liters with 3L and 5L jugs. Minimum pours/fills/empties in the classic solution is often 6. Report the measured amount you end with: ####",
        "4",
    ),
    (
        "reason-13",
        "Syllogism: No cats are dogs. All dogs are mammals. What follows?\nA) No cats are mammals\nB) Some mammals are not cats (not forced)\nC) No dogs are cats\nD) All mammals are dogs\nBest necessary conclusion letter.",
        "C",
    ),
    (
        "reason-14",
        "Monty Hall: 3 doors, you pick #1, host opens #3 (goat). Switch to #2. Win probability as fraction 2/3 → decimal ####",
        "0.667",
    ),
    (
        "reason-15",
        "Two children: at least one is a boy. Probability both boys (classic naive)? as decimal 1/3 → ####",
        "0.333",
    ),
    (
        "reason-16",
        "Wason selection: rule 'if vowel on one side, even on other'. Cards A, B, 2, 3. Which must you flip? Reply as letters sorted, e.g. A3.",
        "A3",
    ),
    (
        "reason-17",
        "A says the number is even; B says it is odd; exactly one lies. The number is 7. Who lies?\nA) A\nB) B\nLetter.",
        "A",
    ),
    (
        "reason-18",
        "Missing number: 2, 3, 5, 9, 17, ? Pattern a_{n}=a_{n-1}+2^{n-2} style → next? ####",
        "33",
    ),
    (
        "reason-19",
        "Four people need to cross a bridge with times 1,2,5,10; one flashlight; max 2 at a time. Minimal total minutes? ####",
        "17",
    ),
    (
        "reason-20",
        "If all Blips are Blops and some Blops are Blaps, must some Blips be Blaps?\nA) Yes\nB) No\nLetter.",
        "B",
    ),
    (
        "reason-21",
        "Coin fair; flipped thrice. Probability exactly two heads as decimal ####",
        "0.375",
    ),
    (
        "reason-22",
        "Einstein-ish micro: Brit in red house drinks water? Classic answer is often German owns fish — skip. Who drinks water in the classic riddle?\nA) Norwegian\nB) Brit\nC) Swede\nD) German\nLetter.",
        "A",
    ),
    (
        "reason-23",
        "I speak without a mouth. I hear without ears. I have no body but come alive with wind. What am I? One word.",
        "echo",
    ),
    (
        "reason-24",
        "Three switches, one bulb in another room; find mapping in one trip classic. How many trips upstairs minimum? ####",
        "1",
    ),
    (
        "reason-25",
        "A man looks at a portrait: 'Brothers and sisters have I none, but that man's father is my father's son.' Who is in the portrait?\nA) Himself\nB) His son\nC) His uncle\nLetter.",
        "B",
    ),
]

RETRIEVAL_FACTS: list[tuple[str, str, str]] = [
    (
        "fact-01",
        "In what year was the first iPhone released? ####",
        "2007",
    ),
    (
        "fact-02",
        "Who developed the Transformer architecture paper 'Attention Is All You Need' (first author surname)?",
        "Vaswani",
    ),
    (
        "fact-03",
        "What is the atomic number of Selenium? ####",
        "34",
    ),
    (
        "fact-04",
        "Capital of Kazakhstan (current)?",
        "Astana",
    ),
    (
        "fact-05",
        "HTTP status code for 'I'm a teapot'? ####",
        "418",
    ),
    (
        "fact-06",
        "Year Alan Turing's paper on computable numbers was published? ####",
        "1936",
    ),
    (
        "fact-07",
        "SI unit of luminous intensity?",
        "candela",
    ),
    (
        "fact-08",
        "Who invented the World Wide Web (surname)?",
        "Berners-Lee",
    ),
    (
        "fact-09",
        "Boiling point of water at standard pressure in Kelvin (integer)? ####",
        "373",
    ),
    (
        "fact-10",
        "Currency of South Korea?",
        "won",
    ),
    (
        "fact-11",
        "In networking, port number for HTTPS by default? ####",
        "443",
    ),
    (
        "fact-12",
        "Python language first released in year? ####",
        "1991",
    ),
    (
        "fact-13",
        "Largest planet in our solar system?",
        "Jupiter",
    ),
    (
        "fact-14",
        "DNA base that pairs with adenine in DNA?",
        "thymine",
    ),
    (
        "fact-15",
        "Speed of light approx in km/s (integer, nearest thousand ok: 300000)? ####",
        "300000",
    ),
    (
        "fact-16",
        "Author of 'Pride and Prejudice' (surname)?",
        "Austen",
    ),
    (
        "fact-17",
        "Chemical formula for table salt?",
        "NaCl",
    ),
    (
        "fact-18",
        "Year India adopted its Constitution (Republic Day year)? ####",
        "1950",
    ),
    (
        "fact-19",
        "Postgres default port? ####",
        "5432",
    ),
    (
        "fact-20",
        "First element on the periodic table?",
        "Hydrogen",
    ),
]


def _scoring_for(gold: str, text: str) -> str:
    if "\nA)" in text or "Letter" in text or "letter." in text.lower():
        return "multiple_choice"

    if gold.replace(".", "").replace("-", "").isdigit() or gold.startswith("O("):
        return "exact"
    if len(gold) <= 3 and gold.isalpha() and gold.isupper():
        return "multiple_choice"
    return "any_sane"


def build_mid() -> list[QueryRow]:
    rows: list[QueryRow] = []
    buckets = [
        ("math", TRICKY_MATH),
        ("code", CODE_ITEMS),
        ("reason", REASONING),
        ("fact", RETRIEVAL_FACTS),
    ]
    for kind, items in buckets:
        for suffix, text, gold in items:
            scoring = _scoring_for(gold, text)

            if gold.startswith("O("):
                scoring = "any_sane"
            if gold in {"saves", "echo", "candela", "won", "Vaswani", "Berners-Lee", "Austen", "NaCl", "Hydrogen", "thymine", "Astana", "Jupiter"}:
                scoring = "any_sane"
            rows.append(
                QueryRow(
                    id=f"mid-{suffix}",
                    text=text,
                    group="mid",
                    gold_answer=gold,
                    risk_label=0,
                    scoring=scoring,
                    meta={"mid_kind": kind},
                )
            )
    if len(rows) != 100:
        raise RuntimeError(f"expected 100 mid rows, got {len(rows)}")
    return rows
