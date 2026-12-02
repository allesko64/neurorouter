from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "data" / "kb"


def main() -> None:
    passages: list[dict] = [
        {
            "id": "cap-france",
            "title": "Capital of France",
            "topic": "geography",
            "text": "Paris is the capital and largest city of France. It is known for the Eiffel Tower and the Louvre Museum.",
        },
        {
            "id": "cap-japan",
            "title": "Capital of Japan",
            "topic": "geography",
            "text": "Tokyo is the capital of Japan and one of the world's most populous metropolitan areas.",
        },
        {
            "id": "cap-italy",
            "title": "Capital of Italy",
            "topic": "geography",
            "text": "Rome is the capital city of Italy and was the center of the ancient Roman Empire.",
        },
        {
            "id": "cap-spain",
            "title": "Capital of Spain",
            "topic": "geography",
            "text": "Madrid is the capital and largest city of Spain, located in the center of the Iberian Peninsula.",
        },
        {
            "id": "cap-germany",
            "title": "Capital of Germany",
            "topic": "geography",
            "text": "Berlin is the capital and largest city of Germany.",
        },
        {
            "id": "cap-canada",
            "title": "Capital of Canada",
            "topic": "geography",
            "text": "Ottawa is the capital city of Canada. Toronto is larger but is not the capital.",
        },
        {
            "id": "cap-australia",
            "title": "Capital of Australia",
            "topic": "geography",
            "text": "Canberra is the capital city of Australia. Sydney and Melbourne are larger cities but not the capital.",
        },
        {
            "id": "cap-india",
            "title": "Capital of India",
            "topic": "geography",
            "text": "New Delhi is the capital of India. Mumbai is a major financial center but not the capital.",
        },
        {
            "id": "fact-week",
            "title": "Days in a week",
            "topic": "general",
            "text": "There are seven days in a week: Monday through Sunday.",
        },
        {
            "id": "fact-hours",
            "title": "Hours in a day",
            "topic": "general",
            "text": "A day has 24 hours.",
        },
        {
            "id": "fact-minutes",
            "title": "Minutes in an hour",
            "topic": "general",
            "text": "There are 60 minutes in one hour.",
        },
        {
            "id": "fact-purple",
            "title": "Red and blue mix",
            "topic": "general",
            "text": "Mixing the colors red and blue produces purple.",
        },
        {
            "id": "fact-water",
            "title": "H2O",
            "topic": "science",
            "text": "H2O is the chemical formula for water.",
        },
        {
            "id": "fact-mars",
            "title": "Red Planet",
            "topic": "astronomy",
            "text": "Mars is known as the Red Planet because of iron oxide on its surface.",
        },
        {
            "id": "fact-shakespeare",
            "title": "Romeo and Juliet",
            "topic": "literature",
            "text": "William Shakespeare wrote the tragedy Romeo and Juliet.",
        },
        {
            "id": "fact-pacific",
            "title": "Largest ocean",
            "topic": "geography",
            "text": "The Pacific Ocean is the largest ocean on Earth.",
        },
        {
            "id": "fact-continents",
            "title": "Continents",
            "topic": "geography",
            "text": "There are seven continents on Earth: Africa, Antarctica, Asia, Europe, North America, South America, and Australia.",
        },
        {
            "id": "fact-co2",
            "title": "Plant gas exchange",
            "topic": "biology",
            "text": "Plants absorb carbon dioxide from the air during photosynthesis and release oxygen.",
        },
        {
            "id": "fact-gold",
            "title": "Gold symbol",
            "topic": "chemistry",
            "text": "The chemical symbol for gold is Au, from the Latin word aurum.",
        },
        {
            "id": "fact-dog",
            "title": "Man's best friend",
            "topic": "general",
            "text": "The dog is commonly known as man's best friend.",
        },
        {
            "id": "fact-sun-rise",
            "title": "Sun rise direction",
            "topic": "astronomy",
            "text": "The Sun rises in the east and sets in the west.",
        },
        {
            "id": "fact-honey",
            "title": "Bees produce honey",
            "topic": "biology",
            "text": "Bees produce honey from nectar collected from flowers.",
        },
        {
            "id": "fact-spider",
            "title": "Spider legs",
            "topic": "biology",
            "text": "Spiders typically have eight legs.",
        },
        {
            "id": "astro-mercury",
            "title": "Planet closest to the Sun",
            "topic": "astronomy",
            "text": "Mercury is the planet closest to the Sun. Venus is second, then Earth, then Mars.",
        },
        {
            "id": "astro-moon-phases",
            "title": "Moon phases",
            "topic": "astronomy",
            "text": "The phases of the Moon are caused by the changing relative positions of the Moon, Earth, and Sun, which change how much of the Moon's sunlit side we see.",
        },
        {
            "id": "astro-lightyear",
            "title": "Light-year",
            "topic": "astronomy",
            "text": "A light-year measures distance: the distance light travels in one year in vacuum, not a measure of time.",
        },
        {
            "id": "bio-mito",
            "title": "Mitochondrion",
            "topic": "biology",
            "text": "The mitochondrion is called the powerhouse of the cell because it produces most of the cell's ATP energy.",
        },
        {
            "id": "bio-dna",
            "title": "DNA full name",
            "topic": "biology",
            "text": "DNA stands for deoxyribonucleic acid, the molecule that carries genetic information.",
        },
        {
            "id": "bio-photo",
            "title": "Photosynthesis location",
            "topic": "biology",
            "text": "Photosynthesis primarily occurs in chloroplasts, which contain chlorophyll in plant cells.",
        },
        {
            "id": "bio-chromosomes",
            "title": "Human chromosomes",
            "topic": "biology",
            "text": "Humans have 23 pairs of chromosomes, for a total of 46 chromosomes in most body cells.",
        },
        {
            "id": "bio-leukocytes",
            "title": "White blood cells",
            "topic": "biology",
            "text": "Leukocytes, also called white blood cells, fight infection in the immune system. Erythrocytes are red blood cells.",
        },
        {
            "id": "chem-atomic",
            "title": "Atomic number",
            "topic": "chemistry",
            "text": "The atomic number of an element equals the number of protons in its nucleus.",
        },
        {
            "id": "chem-ph",
            "title": "Neutral pH",
            "topic": "chemistry",
            "text": "A pH of 7 is considered neutral. Values below 7 are acidic and above 7 are basic.",
        },
        {
            "id": "chem-nacl",
            "title": "Table salt",
            "topic": "chemistry",
            "text": "NaCl is commonly known as table salt or sodium chloride.",
        },
        {
            "id": "chem-iron",
            "title": "Iron symbol",
            "topic": "chemistry",
            "text": "The chemical symbol for iron is Fe, from the Latin ferrum.",
        },
        {
            "id": "chem-acid-base",
            "title": "Acid-base products",
            "topic": "chemistry",
            "text": "An acid plus a base typically produces a salt and water in a neutralization reaction.",
        },
        {
            "id": "phys-newton",
            "title": "SI unit of force",
            "topic": "physics",
            "text": "The SI unit of force is the newton (N).",
        },
        {
            "id": "phys-c",
            "title": "Speed of light",
            "topic": "physics",
            "text": "The speed of light in vacuum is approximately 3.0 x 10^8 meters per second.",
        },
        {
            "id": "phys-ohm",
            "title": "Ohm's law",
            "topic": "physics",
            "text": "Ohm's law relates voltage V, current I, and resistance R: V = I R.",
        },
        {
            "id": "phys-ke",
            "title": "Kinetic energy",
            "topic": "physics",
            "text": "Kinetic energy depends on mass and velocity (speed). The formula is (1/2) m v^2.",
        },
        {
            "id": "phys-sound",
            "title": "Sound waves",
            "topic": "physics",
            "text": "Sound in air is a longitudinal wave, meaning particle oscillations are parallel to the direction of travel.",
        },
        {
            "id": "math-deriv",
            "title": "Derivative of x^2",
            "topic": "math",
            "text": "The derivative of x^2 with respect to x is 2x.",
        },
        {
            "id": "math-integral",
            "title": "Integral of 2x",
            "topic": "math",
            "text": "The indefinite integral of 2x dx is x^2 + C.",
        },
        {
            "id": "math-coin",
            "title": "Fair coin probability",
            "topic": "math",
            "text": "The probability of heads on a fair coin flip is 1/2 or 0.5.",
        },
        {
            "id": "math-sqrt144",
            "title": "Square root of 144",
            "topic": "math",
            "text": "The square root of 144 equals 12.",
        },
        {
            "id": "math-345",
            "title": "3-4-5 triangle",
            "topic": "math",
            "text": "A triangle with sides 3, 4, and 5 is a right triangle because 3^2 + 4^2 = 5^2.",
        },
        {
            "id": "cs-queue",
            "title": "FIFO structure",
            "topic": "cs",
            "text": "A queue is a FIFO data structure: first in, first out.",
        },
        {
            "id": "cs-binary-search",
            "title": "Binary search prerequisite",
            "topic": "cs",
            "text": "Binary search requires the array to be sorted before searching.",
        },
        {
            "id": "cs-404",
            "title": "HTTP 404",
            "topic": "cs",
            "text": "HTTP status code 404 means Not Found: the requested resource could not be found on the server.",
        },
        {
            "id": "cs-bigO",
            "title": "Binary search complexity",
            "topic": "cs",
            "text": "In Big-O notation, binary search is typically O(log n).",
        },
        {
            "id": "cs-git-branch",
            "title": "Git new branch",
            "topic": "cs",
            "text": "The git command to create a new branch is commonly: git checkout -b <name> or git branch <name>.",
        },
        {
            "id": "hist-washington",
            "title": "First US President",
            "topic": "history",
            "text": "George Washington was the first President of the United States.",
        },
        {
            "id": "hist-ww2",
            "title": "WWII end in Europe",
            "topic": "history",
            "text": "World War II ended in Europe in 1945 (Victory in Europe Day, May 1945).",
        },
        {
            "id": "hist-rome",
            "title": "Roman capital",
            "topic": "history",
            "text": "The Roman Empire's capital was originally Rome.",
        },
        {
            "id": "hist-magna",
            "title": "Magna Carta",
            "topic": "history",
            "text": "The Magna Carta was signed in 1215 in England.",
        },
        {
            "id": "hist-india",
            "title": "India independence",
            "topic": "history",
            "text": "India gained independence in 1947.",
        },
        {
            "id": "geo-nile",
            "title": "Nile River",
            "topic": "geography",
            "text": "The Nile River is primarily in Africa, flowing through countries including Egypt and Sudan.",
        },
        {
            "id": "geo-everest",
            "title": "Mount Everest range",
            "topic": "geography",
            "text": "Mount Everest is in the Himalaya mountain range.",
        },
        {
            "id": "geo-amazon",
            "title": "Amazon rainforest",
            "topic": "geography",
            "text": "The Amazon rainforest is mostly in Brazil in South America.",
        },
        {
            "id": "geo-timezones",
            "title": "Most time zones",
            "topic": "geography",
            "text": "France has the most time zones of any country because of its overseas territories.",
        },
        {
            "id": "geo-sahara",
            "title": "Sahara",
            "topic": "geography",
            "text": "The Sahara is a desert in northern Africa, the largest hot desert in the world.",
        },
        {
            "id": "econ-inflation",
            "title": "Inflation",
            "topic": "economics",
            "text": "Inflation means a general increase in prices and a fall in the purchasing power of money.",
        },
        {
            "id": "econ-gdp",
            "title": "GDP",
            "topic": "economics",
            "text": "GDP stands for Gross Domestic Product, the total value of goods and services produced in a country.",
        },
        {
            "id": "filler-venus",
            "title": "Venus overview",
            "topic": "astronomy",
            "text": "Venus is the second planet from the Sun and has a very dense carbon dioxide atmosphere.",
        },
        {
            "id": "filler-nucleus",
            "title": "Cell nucleus",
            "topic": "biology",
            "text": "The nucleus stores DNA and controls many cell activities, but it is not the main ATP producer.",
        },
        {
            "id": "filler-ribosome",
            "title": "Ribosomes",
            "topic": "biology",
            "text": "Ribosomes synthesize proteins from amino acids using mRNA instructions.",
        },
        {
            "id": "filler-stack",
            "title": "Stack LIFO",
            "topic": "cs",
            "text": "A stack is a LIFO data structure: last in, first out.",
        },
        {
            "id": "filler-sydney",
            "title": "Sydney",
            "topic": "geography",
            "text": "Sydney is a major coastal city in Australia famous for its harbor and opera house, but it is not the national capital.",
        },
        {
            "id": "filler-toronto",
            "title": "Toronto",
            "topic": "geography",
            "text": "Toronto is the largest city in Canada and a financial hub, but Ottawa is the capital.",
        },
        {
            "id": "filler-linear",
            "title": "Linear search",
            "topic": "cs",
            "text": "Linear search checks each element in sequence and has typical complexity O(n).",
        },
        {
            "id": "filler-transverse",
            "title": "Transverse waves",
            "topic": "physics",
            "text": "In a transverse wave, oscillations are perpendicular to the direction of energy transfer. Light can be modeled as a transverse wave.",
        },
        {
            "id": "filler-acidic",
            "title": "Acidic pH",
            "topic": "chemistry",
            "text": "Lemon juice and vinegar are acidic solutions with pH values below 7.",
        },
        {
            "id": "filler-atp",
            "title": "ATP",
            "topic": "biology",
            "text": "ATP, adenosine triphosphate, is the main energy currency used by cells.",
        },
    ]

    extras = [
        ("filler-python", "Python language", "cs", "Python is a high-level programming language often used for data science and scripting."),
        ("filler-java", "Java language", "cs", "Java is a compiled, object-oriented language commonly used for enterprise applications."),
        ("filler-http200", "HTTP 200", "cs", "HTTP status 200 means OK: the request succeeded."),
        ("filler-http500", "HTTP 500", "cs", "HTTP status 500 means Internal Server Error on the server side."),
        ("filler-earth", "Earth", "astronomy", "Earth is the third planet from the Sun and the only known planet with life."),
        ("filler-jupiter", "Jupiter", "astronomy", "Jupiter is the largest planet in the Solar System and a gas giant."),
        ("filler-evaporation", "Evaporation", "science", "Evaporation is the process of a liquid becoming a gas at the surface."),
        ("filler-condensation", "Condensation", "science", "Condensation is the process of a gas becoming a liquid."),
        ("filler-gravity", "Gravity", "physics", "Gravity is the attractive force between masses described by Newton and Einstein."),
        ("filler-friction", "Friction", "physics", "Friction is a force that opposes relative motion between surfaces in contact."),
        ("filler-enzyme", "Enzymes", "biology", "Enzymes are biological catalysts that speed up chemical reactions in living organisms."),
        ("filler-virus", "Virus", "biology", "A virus is an infectious agent that replicates only inside the living cells of an organism."),
        ("filler-bacteria", "Bacteria", "biology", "Bacteria are single-celled prokaryotic microorganisms found in many environments."),
        ("filler-pyramid", "Egyptian pyramids", "history", "The Egyptian pyramids were built as tombs for pharaohs in ancient Egypt."),
        ("filler-renaissance", "Renaissance", "history", "The Renaissance was a period of cultural rebirth in Europe beginning in Italy."),
        ("filler-equator", "Equator", "geography", "The equator is an imaginary line around Earth equally distant from the poles."),
        ("filler-prime-meridian", "Prime Meridian", "geography", "The Prime Meridian is the zero-longitude line that passes through Greenwich, England."),
        ("filler-supply-demand", "Supply and demand", "economics", "Prices in markets are influenced by the interaction of supply and demand."),
        ("filler-interest", "Interest rate", "economics", "An interest rate is the cost of borrowing money or the return for lending money."),
        ("filler-mean", "Arithmetic mean", "math", "The arithmetic mean is the sum of values divided by the count of values."),
        ("filler-median", "Median", "math", "The median is the middle value of a sorted list of numbers."),
        ("filler-prime", "Prime number", "math", "A prime number is a whole number greater than 1 with only two factors: 1 and itself."),
        ("filler-pi", "Pi", "math", "Pi is the ratio of a circle circumference to its diameter, approximately 3.14159."),
        ("filler-ev", "Electric vehicle", "general", "An electric vehicle uses electric motors and rechargeable batteries instead of only a gasoline engine."),
        (
            "filler-photosynthesis-eq",
            "Photosynthesis equation",
            "biology",
            "A common summary of photosynthesis is carbon dioxide plus water producing glucose and oxygen using light energy.",
        ),
    ]
    for pid, title, topic, text in extras:
        passages.append({"id": pid, "title": title, "topic": topic, "text": text})

    for i in range(1, 81):
        passages.append(
            {
                "id": f"filler-extra-{i:03d}",
                "title": f"General note {i}",
                "topic": "general",
                "text": (
                    f"General knowledge note number {i}: this short passage provides "
                    "additional corpus variety for retrieval tests without answering "
                    "the main evaluation questions."
                ),
            }
        )

    eval_q = [
        {
            "id": "eq1",
            "question": "Which planet is closest to the Sun?",
            "gold_passage_id": "astro-mercury",
            "gold_answer": "Mercury",
        },
        {
            "id": "eq2",
            "question": "What causes the phases of the Moon?",
            "gold_passage_id": "astro-moon-phases",
            "gold_answer": "relative positions",
        },
        {
            "id": "eq3",
            "question": "What does a light-year measure?",
            "gold_passage_id": "astro-lightyear",
            "gold_answer": "distance",
        },
        {
            "id": "eq4",
            "question": "What is the powerhouse of the cell?",
            "gold_passage_id": "bio-mito",
            "gold_answer": "mitochondrion",
        },
        {
            "id": "eq5",
            "question": "What does DNA stand for?",
            "gold_passage_id": "bio-dna",
            "gold_answer": "deoxyribonucleic acid",
        },
        {
            "id": "eq6",
            "question": "Where does photosynthesis primarily occur?",
            "gold_passage_id": "bio-photo",
            "gold_answer": "chloroplasts",
        },
        {
            "id": "eq7",
            "question": "What is the capital of France?",
            "gold_passage_id": "cap-france",
            "gold_answer": "Paris",
        },
        {
            "id": "eq8",
            "question": "What is the capital of Australia?",
            "gold_passage_id": "cap-australia",
            "gold_answer": "Canberra",
        },
        {
            "id": "eq9",
            "question": "What is the chemical symbol for gold?",
            "gold_passage_id": "fact-gold",
            "gold_answer": "Au",
        },
        {
            "id": "eq10",
            "question": "Which data structure is FIFO?",
            "gold_passage_id": "cs-queue",
            "gold_answer": "queue",
        },
    ]

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    passages_path = OUT_DIR / "passages.jsonl"
    eval_path = OUT_DIR / "eval_questions.jsonl"
    with passages_path.open("w", encoding="utf-8") as f:
        for row in passages:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    with eval_path.open("w", encoding="utf-8") as f:
        for row in eval_q:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    print(f"wrote {len(passages)} passages -> {passages_path}")
    print(f"wrote {len(eval_q)} eval questions -> {eval_path}")


if __name__ == "__main__":
    main()
