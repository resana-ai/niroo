import re
from dataclasses import dataclass, field
from enum import StrEnum

from niroo_domain.text import loose


class Industry(StrEnum):
    CAFE_RESTAURANT = "cafe_restaurant"
    RETAIL = "retail"
    OFFICE = "office"
    WORKSHOP = "workshop"
    CLINIC = "clinic"
    STARTUP = "startup"
    OTHER = "other"


INDUSTRY_LABELS: dict[Industry, str] = {
    Industry.CAFE_RESTAURANT: "Café & restaurant",
    Industry.RETAIL: "Retail",
    Industry.OFFICE: "Office",
    Industry.WORKSHOP: "Workshop",
    Industry.CLINIC: "Clinic",
    Industry.STARTUP: "Startup",
    Industry.OTHER: "Other",
}


@dataclass(frozen=True, slots=True)
class Skill:
    key: str
    question: str
    requirement: str


@dataclass(frozen=True, slots=True)
class Role:
    title: str
    synonyms: tuple[str, ...]
    industry: Industry
    duties: tuple[str, ...]
    skill: Skill | None = None
    family: str = "frontline"


ROLES: tuple[Role, ...] = (
    Role(
        "Barista",
        ("barista", "baristas", "coffee maker", "باریستا", "باریستار", "بارمن", "کافی من"),
        Industry.CAFE_RESTAURANT,
        (
            "Preparing hot and cold drinks",
            "Keeping the bar station clean and tidy",
            "Friendly customer service",
        ),
        Skill(
            "espresso",
            "Have you worked with an espresso machine?",
            "Experience with an espresso machine",
        ),
    ),
    Role(
        "Waiter",
        (
            "waiter",
            "waitress",
            "server",
            "waiting staff",
            "گارسون",
            "گارسن",
            "پیشخدمت",
            "سالن دار",
            "سالندار",
            "مهماندار سالن",
        ),
        Industry.CAFE_RESTAURANT,
        ("Taking orders and serving", "Setting and clearing tables", "Looking after guests"),
        Skill(
            "service",
            "Have you taken orders and served tables in a café or restaurant?",
            "Table service experience",
        ),
    ),
    Role(
        "Cook",
        ("cook", "chef", "head chef", "آشپز", "سرآشپز", "سر آشپز", "شف"),
        Industry.CAFE_RESTAURANT,
        ("Cooking the menu dishes", "Keeping the kitchen hygienic", "Preparing ingredients"),
        Skill(
            "cooking", "Have you cooked in a restaurant kitchen?", "Restaurant cooking experience"
        ),
    ),
    Role(
        "Kitchen assistant",
        (
            "kitchen assistant",
            "kitchen helper",
            "prep cook",
            "commis",
            "کمک آشپز",
            "کمک‌آشپز",
            "دستیار آشپز",
        ),
        Industry.CAFE_RESTAURANT,
        ("Preparing ingredients", "Helping the cook", "Cleaning the kitchen"),
        None,
    ),
    Role(
        "Pizza maker",
        ("pizza maker", "pizza chef", "pizzaiolo", "پیتزا زن", "پیتزازن", "پیتزاپز"),
        Industry.CAFE_RESTAURANT,
        ("Making dough and pizzas", "Working the oven"),
        Skill("pizza", "Have you worked with a pizza oven?", "Pizza oven experience"),
    ),
    Role(
        "Pastry chef",
        ("pastry chef", "baker", "pastry cook", "شیرینی پز", "شیرینی‌پز", "قناد", "قنّاد"),
        Industry.CAFE_RESTAURANT,
        ("Baking pastries and cakes", "Decorating"),
        Skill("pastry", "Do you have pastry or baking experience?", "Pastry experience"),
    ),
    Role(
        "Cashier",
        (
            "cashier",
            "cashiers",
            "till operator",
            "صندوقدار",
            "صندوق دار",
            "صندوق‌دار",
            "کاشیر",
            "مسئول صندوق",
        ),
        Industry.RETAIL,
        ("Running the till and card reader", "End-of-day cash up", "Friendly customer service"),
        Skill(
            "pos", "Have you used a shop till and card reader?", "Till and card reader experience"
        ),
    ),
    Role(
        "Sales associate",
        (
            "sales associate",
            "sales assistant",
            "shop assistant",
            "salesperson",
            "store clerk",
            "retail assistant",
            "فروشنده",
            "فروشنده مغازه",
            "فروشنده فروشگاه",
            "ویترین دار",
        ),
        Industry.RETAIL,
        ("Helping customers and selling", "Arranging shelves", "Running the till when needed"),
        Skill("sales", "Do you have in-store sales experience?", "In-store sales experience"),
    ),
    Role(
        "Stock keeper",
        (
            "stock keeper",
            "warehouse keeper",
            "storekeeper",
            "warehouse worker",
            "انباردار",
            "انبار دار",
            "مسئول انبار",
        ),
        Industry.RETAIL,
        ("Receiving and dispatching goods", "Counting stock", "Keeping the warehouse in order"),
        Skill("inventory", "Have you worked in a warehouse?", "Warehouse experience"),
    ),
    Role(
        "Courier",
        (
            "courier",
            "delivery rider",
            "delivery driver",
            "motorbike courier",
            "پیک",
            "پیک موتوری",
            "موتوری",
            "پیک موتور",
        ),
        Industry.RETAIL,
        ("Delivering orders", "Handing over and settling with customers"),
        Skill(
            "motorcycle", "Do you have a motorbike and a motorbike licence?", "Motorbike licence"
        ),
        "driver",
    ),
    Role(
        "Driver",
        ("driver", "chauffeur", "راننده", "شوفر"),
        Industry.OTHER,
        ("Driving and transport", "Looking after the vehicle"),
        Skill("license", "Do you have a class B driving licence?", "Class B driving licence"),
        "driver",
    ),
    Role(
        "Receptionist",
        ("receptionist", "front desk", "secretary", "منشی", "مسئول پذیرش", "پذیرش", "رسپشن"),
        Industry.OFFICE,
        ("Answering phones and visitors", "Booking appointments", "Office tasks"),
        Skill(
            "office",
            "Are you comfortable with computers and office software?",
            "Computer and phone skills",
        ),
        "office",
    ),
    Role(
        "Accountant",
        ("accountant", "bookkeeper", "accounting assistant", "حسابدار", "کمک حسابدار", "حسابداری"),
        Industry.OFFICE,
        ("Recording financial documents", "Using accounting software", "Monthly reports"),
        Skill("accounting", "Have you used accounting software?", "Accounting software experience"),
        "office",
    ),
    Role(
        "Office clerk",
        (
            "office clerk",
            "office assistant",
            "administrator",
            "admin assistant",
            "typist",
            "کارمند اداری",
            "مسئول دفتر",
            "کارمند دفتری",
            "تایپیست",
        ),
        Industry.OFFICE,
        ("Office tasks", "Filing", "Helping visitors"),
        Skill(
            "office", "Are you comfortable with computers and office software?", "Computer skills"
        ),
        "office",
    ),
    Role(
        "Cleaner",
        (
            "cleaner",
            "janitor",
            "housekeeper",
            "tea server",
            "نظافتچی",
            "خدماتی",
            "نیروی خدمات",
            "آبدارچی",
            "مستخدم",
        ),
        Industry.OTHER,
        ("Cleaning the premises", "Serving refreshments"),
        None,
    ),
    Role(
        "Security guard",
        ("security guard", "guard", "watchman", "نگهبان", "حراست"),
        Industry.OTHER,
        ("Shift-based guarding", "Controlling entry and exit"),
        None,
    ),
    Role(
        "General worker",
        ("general worker", "labourer", "laborer", "helper", "کارگر", "کارگر ساده", "نیروی ساده"),
        Industry.WORKSHOP,
        ("Helping on the production line", "Moving goods"),
        None,
    ),
    Role(
        "Machine operator",
        (
            "machine operator",
            "production operator",
            "operator",
            "اپراتور",
            "اپراتور دستگاه",
            "اپراتور تولید",
        ),
        Industry.WORKSHOP,
        ("Running production machines", "Basic quality checks"),
        Skill("machine", "Have you worked with production machines?", "Machine experience"),
    ),
    Role(
        "Technician",
        (
            "technician",
            "repairer",
            "repair technician",
            "service technician",
            "تکنسین",
            "تعمیرکار",
            "سرویس کار",
        ),
        Industry.WORKSHOP,
        ("Installation and repair", "Troubleshooting"),
        Skill("repair", "Do you have repair experience?", "Repair and troubleshooting experience"),
    ),
    Role(
        "Welder",
        ("welder", "welders", "جوشکار", "جوش کار"),
        Industry.WORKSHOP,
        ("Welding parts",),
        Skill("welding", "Can you do arc or CO2 welding?", "Welding skills"),
    ),
    Role(
        "Tailor",
        ("tailor", "seamstress", "sewing machinist", "machinist", "خیاط", "چرخکار", "چرخ کار"),
        Industry.WORKSHOP,
        ("Sewing with an industrial machine",),
        Skill(
            "sewing",
            "Have you used an industrial sewing machine?",
            "Industrial sewing machine experience",
        ),
    ),
    Role(
        "Dental assistant",
        (
            "dental assistant",
            "dental nurse",
            "medical assistant",
            "clinic assistant",
            "دستیار دندانپزشک",
            "دستیار دندان پزشک",
            "دستیار مطب",
            "دستیار پزشک",
        ),
        Industry.CLINIC,
        (
            "Assisting the dentist during treatment",
            "Sterilising instruments",
            "Booking appointments",
        ),
        Skill(
            "clinic",
            "Have you worked as an assistant in a practice or clinic?",
            "Clinic assistant experience",
        ),
    ),
    Role(
        "Nurse",
        ("nurse", "nursing assistant", "care assistant", "پرستار", "بهیار", "کمک پرستار"),
        Industry.CLINIC,
        ("Patient care", "Keeping records"),
        Skill(
            "nursing",
            "Do you have a nursing qualification or course?",
            "Nursing qualification or course",
        ),
    ),
    Role(
        "Developer",
        (
            "developer",
            "software developer",
            "programmer",
            "software engineer",
            "frontend developer",
            "backend developer",
            "full stack developer",
            "برنامه نویس",
            "برنامه‌نویس",
            "توسعه دهنده",
            "دولوپر",
            "فرانت اند",
            "بک اند",
            "فول استک",
        ),
        Industry.STARTUP,
        ("Building the product", "Fixing bugs", "Working in a team with Git"),
        Skill("coding", "Have you worked with Git and a web framework?", "Git and a web framework"),
        "knowledge",
    ),
    Role(
        "Graphic designer",
        (
            "graphic designer",
            "designer",
            "visual designer",
            "طراح گرافیک",
            "گرافیست",
            "طراح",
            "دیزاینر",
        ),
        Industry.STARTUP,
        ("Designing posts and banners", "Visual identity"),
        Skill("design", "Do you have a design portfolio?", "A design portfolio"),
        "knowledge",
    ),
    Role(
        "Sales specialist",
        (
            "sales specialist",
            "sales representative",
            "sales rep",
            "telesales",
            "marketer",
            "کارشناس فروش",
            "بازاریاب",
            "فروش تلفنی",
            "ویزیتور",
            "کارشناس بازاریابی",
        ),
        Industry.STARTUP,
        ("Calling customers", "Following up sales", "Logging in the CRM"),
        Skill("sales", "Do you have sales or marketing experience?", "Sales experience"),
        "knowledge",
    ),
    Role(
        "Customer support",
        (
            "customer support",
            "support agent",
            "customer service",
            "call centre agent",
            "call center agent",
            "پشتیبان",
            "پشتیبانی",
            "کارشناس پشتیبانی",
            "اپراتور تلفن",
            "کال سنتر",
        ),
        Industry.STARTUP,
        ("Answering customers by phone and chat", "Logging requests"),
        Skill("support", "Do you have customer support experience?", "Customer support experience"),
        "knowledge",
    ),
    Role(
        "Hairdresser",
        (
            "hairdresser",
            "hair stylist",
            "beautician",
            "make-up artist",
            "nail technician",
            "آرایشگر",
            "آرایشگاه",
            "میکاپ",
            "ناخن کار",
            "کوتاه کننده مو",
        ),
        Industry.OTHER,
        ("Beauty services", "Friendly customer service"),
        Skill("beauty", "Have you worked in a salon?", "Salon experience"),
    ),
)

_ROLE_INDEX: list[tuple[str, Role]] = sorted(
    ((loose(s), r) for r in ROLES for s in (r.title, *r.synonyms)), key=lambda x: -len(x[0])
)


@dataclass(frozen=True, slots=True)
class RoleMatch:
    role: Role | None
    title: str
    start: int
    end: int


def find_role(text: str) -> RoleMatch | None:
    norm = loose(text)
    best: RoleMatch | None = None
    for synonym, role in _ROLE_INDEX:
        match = re.search(
            rf"(?<![\w]){re.escape(synonym)}(?:ی|ای|یی|ها|های|ان|s|es)?(?![\w])", norm
        )
        if match and (
            best is None
            or match.start() < best.start
            or (match.start() == best.start and len(synonym) > best.end - best.start)
        ):
            best = RoleMatch(role, role.title, match.start(), match.end())
    if best is not None:
        return best
    generic = re.search(
        r"(?:یه|یک|دو|سه|چند)\s+(?:تا\s+|نفر\s+)?([\w ]{2,24}?)\s+(?:می ?خوام|می ?خواهم|لازم دارم|نیاز دارم|لازمه|میخوایم|می خواهیم|استخدام)",
        norm,
    )
    if generic:
        title = generic.group(1).strip().removesuffix("ی").strip()
        if title and title not in {"نفر", "نیرو", "کارمند"}:
            return RoleMatch(None, title, generic.start(1), generic.end(1))
    english = re.search(
        r"(?:need|needs|looking for|hiring|hire|want|seeking|recruiting)\s+(?:an?\s+|some\s+|\d+\s+|two\s+|three\s+)?([a-z][a-z -]{2,30}?)(?=\s+(?:for|in|at|on|who|with|from|to)\b|[.,!]|$)",
        norm,
    )
    if english:
        title = (
            english.group(1).strip().removesuffix("s")
            if english.group(1).endswith("ers")
            else english.group(1).strip()
        )
        if title and title.split()[0] not in {
            "someone",
            "somebody",
            "people",
            "folks",
            "staff",
            "person",
            "help",
            "new",
            "workers",
            "employees",
            "talent",
            "anyone",
        }:
            return RoleMatch(None, title.capitalize(), english.start(1), english.end(1))
    return None


@dataclass(frozen=True, slots=True)
class City:
    name: str
    province: str
    aliases: tuple[str, ...] = field(default_factory=tuple)


CITIES: tuple[City, ...] = (
    City("Tehran", "Tehran", ("تهران",)),
    City("Mashhad", "Razavi Khorasan", ("مشهد",)),
    City(
        "Isfahan",
        "Isfahan",
        (
            "اصفهان",
            "esfahan",
        ),
    ),
    City("Karaj", "Alborz", ("کرج",)),
    City("Shiraz", "Fars", ("شیراز",)),
    City("Tabriz", "East Azerbaijan", ("تبریز",)),
    City("Qom", "Qom", ("قم",)),
    City(
        "Ahvaz",
        "Khuzestan",
        (
            "اهواز",
            "ahwaz",
        ),
    ),
    City("Kermanshah", "Kermanshah", ("کرمانشاه",)),
    City(
        "Urmia",
        "West Azerbaijan",
        (
            "ارومیه",
            "orumiyeh",
        ),
    ),
    City("Rasht", "Gilan", ("رشت",)),
    City("Zahedan", "Sistan and Baluchestan", ("زاهدان",)),
    City("Hamadan", "Hamadan", ("همدان",)),
    City("Kerman", "Kerman", ("کرمان",)),
    City("Yazd", "Yazd", ("یزد",)),
    City("Ardabil", "Ardabil", ("اردبیل",)),
    City(
        "Bandar Abbas",
        "Hormozgan",
        (
            "بندرعباس",
            "بندر عباس",
        ),
    ),
    City("Arak", "Markazi", ("اراک",)),
    City("Zanjan", "Zanjan", ("زنجان",)),
    City("Qazvin", "Qazvin", ("قزوین",)),
    City("Sanandaj", "Kurdistan", ("سنندج",)),
    City(
        "Khorramabad",
        "Lorestan",
        (
            "خرم‌آباد",
            "خرم آباد",
        ),
    ),
    City("Gorgan", "Golestan", ("گرگان",)),
    City("Sari", "Mazandaran", ("ساری",)),
    City("Babol", "Mazandaran", ("بابل",)),
    City("Amol", "Mazandaran", ("آمل",)),
    City("Kashan", "Isfahan", ("کاشان",)),
    City("Dezful", "Khuzestan", ("دزفول",)),
    City("Bushehr", "Bushehr", ("بوشهر",)),
    City("Bojnurd", "North Khorasan", ("بجنورد",)),
    City("Birjand", "South Khorasan", ("بیرجند",)),
    City("Ilam", "Ilam", ("ایلام",)),
    City("Shahrekord", "Chaharmahal and Bakhtiari", ("شهرکرد",)),
    City("Yasuj", "Kohgiluyeh and Boyer-Ahmad", ("یاسوج",)),
    City("Semnan", "Semnan", ("سمنان",)),
    City("Marvdasht", "Fars", ("مرودشت",)),
    City("Kish", "Hormozgan", ("کیش",)),
    City("Qeshm", "Hormozgan", ("قشم",)),
    City("Shahriar", "Tehran", ("شهریار",)),
    City("Eslamshahr", "Tehran", ("اسلامشهر",)),
    City("Pardis", "Tehran", ("پردیس",)),
    City(
        "Neyshabur",
        "Razavi Khorasan",
        (
            "نیشابور",
            "nishapur",
        ),
    ),
    City("Sabzevar", "Razavi Khorasan", ("سبزوار",)),
    City(
        "Najafabad",
        "Isfahan",
        (
            "نجف‌آباد",
            "نجف آباد",
        ),
    ),
    City("Varamin", "Tehran", ("ورامین",)),
    City("Kazerun", "Fars", ("کازرون",)),
    City("Lahijan", "Gilan", ("لاهیجان",)),
    City(
        "Anzali",
        "Gilan",
        (
            "انزلی",
            "بندر انزلی",
            "bandar anzali",
        ),
    ),
)
_CITY_INDEX: list[tuple[str, City]] = sorted(
    ((loose(n), c) for c in CITIES for n in (c.name, *c.aliases)), key=lambda x: -len(x[0])
)


def find_city(text: str) -> City | None:
    norm = loose(text)
    for name, city in _CITY_INDEX:
        if re.search(rf"(?<![\w]){re.escape(name)}(?![\w])", norm):
            return city
    return None


def city_by_name(name: str) -> City | None:
    return find_city(name)


@dataclass(frozen=True, slots=True)
class IndustryTemplate:
    industry: Industry
    question_order: tuple[str, ...]
    default_benefits: tuple[str, ...]


TEMPLATES: dict[Industry, IndustryTemplate] = {
    Industry.CAFE_RESTAURANT: IndustryTemplate(
        Industry.CAFE_RESTAURANT, ("hours", "salary", "experience", "area"), ("Staff meals",)
    ),
    Industry.RETAIL: IndustryTemplate(
        Industry.RETAIL, ("hours", "salary", "experience", "area"), ()
    ),
    Industry.OFFICE: IndustryTemplate(
        Industry.OFFICE, ("hours", "salary", "experience", "area", "start"), ()
    ),
    Industry.WORKSHOP: IndustryTemplate(
        Industry.WORKSHOP, ("hours", "salary", "experience", "area"), ("Staff shuttle",)
    ),
    Industry.CLINIC: IndustryTemplate(
        Industry.CLINIC, ("hours", "salary", "experience", "area"), ()
    ),
    Industry.STARTUP: IndustryTemplate(
        Industry.STARTUP,
        ("hours", "salary", "experience", "start", "area"),
        ("Remote work part of the week",),
    ),
    Industry.OTHER: IndustryTemplate(
        Industry.OTHER, ("hours", "salary", "experience", "area", "start"), ()
    ),
}
