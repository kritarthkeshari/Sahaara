"""The home remedies the app may suggest (S18). Data only: the rules are in home_remedies.py.

Every remedy and every warning comes from a public health page, read on
READ_ON. The list is fixed, and no AI writes or picks from it: an invented
remedy could hurt someone, and a fixed list can be checked line by line.
No doctor has reviewed it, and the screen says so.

How to read an entry:
- `conditions`: the diagnoses it's for (keys of CONDITIONS in home_remedies.py).
- `popular`: often suggested at home, but with weak evidence. The app never
  calls one of these "good to do"; it says what to check.
- `ask_first`: needs the doctor's yes for everyone.
- `cautions`: what in the parent's records speaks against it, and why. `because`
  names groups from home_remedies.py; the first one found in the records counts.
- `foods`: words that would name it in a recorded allergy.
"""

from dataclasses import dataclass
from datetime import date

READ_ON = date(2026, 12, 22)


@dataclass(frozen=True)
class Source:
    name: str
    url: str


@dataclass(frozen=True)
class Caution:
    because: tuple[str, ...]
    reason: str  # follows "Because of Glimepiride:", so it starts in lower case
    source: Source
    # tip: good to know, the remedy is still fine | ask: ask the doctor first | avoid: leave it out
    level: str = "ask"


@dataclass(frozen=True)
class Remedy:
    key: str
    icon: str
    title: str
    how: str
    why: str
    conditions: tuple[str, ...]
    sources: tuple[Source, ...]
    popular: bool = False
    ask_first: bool = False
    cautions: tuple[Caution, ...] = ()
    foods: tuple[str, ...] = ()


# --- Sources --------------------------------------------------------------------

_NHS = "https://www.nhs.uk/"
_NCCIH = "https://www.nccih.nih.gov/health/"
_NIDDK = "https://www.niddk.nih.gov/health-information/"
_MSK = "https://www.mskcc.org/cancer-care/integrative-medicine/herbs/"

NHS_DIABETES = Source("NHS: type 2 diabetes", _NHS + "conditions/type-2-diabetes/treatment/")
NHS_LOW_SUGAR = Source("NHS: low blood sugar",
                       _NHS + "conditions/low-blood-sugar-hypoglycaemia/")
NHS_SUGAR = Source("NHS: sugar",
                   _NHS + "live-well/eat-well/food-types/"
                          "how-does-sugar-in-our-diet-affect-our-health/")
NHS_BP = Source("NHS: high blood pressure", _NHS + "conditions/high-blood-pressure/")
NHS_CHOLESTEROL = Source("NHS: cholesterol", _NHS + "conditions/high-cholesterol/"
                                                    "how-to-lower-your-cholesterol/")
NHS_HEARTBURN = Source("NHS: heartburn", _NHS + "conditions/heartburn-and-acid-reflux/")
NHS_CONSTIPATION = Source("NHS: constipation", _NHS + "conditions/constipation/")
NHS_ISABGOL = Source("NHS: ispaghula husk", _NHS + "medicines/ispaghula-husk/")
NHS_JOINTS = Source("NHS: osteoarthritis", _NHS + "conditions/osteoarthritis/treatment/")
NHS_ANAEMIA = Source("NHS: low iron", _NHS + "conditions/iron-deficiency-anaemia/")
NHS_WARFARIN = Source("NHS: warfarin", _NHS + "medicines/warfarin/")
NHS_THYROXINE = Source("NHS: levothyroxine", _NHS + "medicines/levothyroxine/")
NHS_LOSARTAN = Source("NHS: losartan", _NHS + "medicines/losartan/")
NHS_COUGH = Source("NHS: cough", _NHS + "symptoms/cough/")
NHS_KIDNEY = Source("NHS: kidney disease", _NHS + "conditions/kidney-disease/living-with/")
NHS_HEART_FAILURE = Source("NHS: heart failure", _NHS + "conditions/heart-failure/")
WHO_SALT = Source("WHO: sodium", "https://www.who.int/news-room/fact-sheets/detail/sodium-reduction")
# NIH: the US National Institutes of Health (its NCCIH and NIDDK institutes).
NIH_GARLIC = Source("NIH: garlic", _NCCIH + "garlic")
NIH_METHI = Source("NIH: fenugreek", _NCCIH + "fenugreek")
NIH_MULETHI = Source("NIH: licorice root", _NCCIH + "licorice-root")
NIH_HALDI = Source("NIH: turmeric", _NCCIH + "turmeric")
NIH_ASHWAGANDHA = Source("NIH: ashwagandha", _NCCIH + "ashwagandha")
NIH_FEET = Source("NIH: diabetes and feet",
                  _NIDDK + "diabetes/overview/preventing-problems/foot-problems")
NIH_KIDNEY = Source("NIH: eating with kidney disease",
                    _NIDDK + "kidney-disease/chronic-kidney-disease-ckd/"
                             "healthy-eating-adults-chronic-kidney-disease")
# Memorial Sloan Kettering, a cancer hospital in New York with a public herb database.
MSK_KARELA = Source("MSKCC: bitter melon", _MSK + "bitter-melon")
MSK_HALDI = Source("MSKCC: turmeric", _MSK + "turmeric")
AHA_FLUIDS = Source("American Heart Association",
                    "https://www.heart.org/en/health-topics/heart-failure/"
                    "treatment-options-for-heart-failure/lifestyle-changes-for-heart-failure")

# --- Cautions used by more than one remedy ----------------------------------------

KIDNEY_FOOD = Caution(("kidney",), "some foods have too much potassium or phosphate for weak "
                      "kidneys, so ask a dietitian first.", NHS_KIDNEY)
FLUID_LIMIT = "there may be a daily limit on fluids, so ask how much is right."

# --- The list -----------------------------------------------------------------------

REMEDIES = (
    # More than one condition
    Remedy("walk", "🚶", "A 30-minute walk, 5 days a week",
           "Brisk enough to be a little out of breath.",
           "The NHS advises 150 minutes a week for diabetes, blood pressure and cholesterol. A "
           "daily walk can help constipation, and regular exercise helps osteoarthritis.",
           ("diabetes", "bp", "cholesterol", "constipation", "joints"),
           (NHS_DIABETES, NHS_BP, NHS_CHOLESTEROL, NHS_CONSTIPATION, NHS_JOINTS),
           cautions=(
               Caution(("medicines that can drop sugar",), "blood sugar can go low, so carry "
                       "something sweet and don't skip the meal before.", NHS_LOW_SUGAR, "tip"),
               Caution(("heart failure",), "ask which exercise is safe before starting.",
                       NHS_HEART_FAILURE),
               Caution(("joints",), "ask the doctor or a physiotherapist for a plan before "
                       "starting new exercise.", NHS_JOINTS),
           )),
    Remedy("grains", "🍲", "Whole grains, dal and vegetables",
           "Whole-wheat roti, oats or dalia, with dal, chana or rajma and a sabzi. One small "
           "change a week is easier to keep.",
           "The NHS advises these foods for type 2 diabetes, and whole grains for high "
           "cholesterol.",
           ("diabetes", "cholesterol"), (NHS_DIABETES, NHS_CHOLESTEROL),
           cautions=(KIDNEY_FOOD,),
           foods=("wheat", "gluten", "oats", "chickpea", "chickpeas", "chana", "lentil",
                  "lentils", "dal", "beans", "rajma")),
    Remedy("chai", "☕", "Fewer cups of chai and coffee",
           "Count cola too: all three have caffeine.",
           "Too much caffeine isn't advised with high blood pressure. When iron is low, large "
           "amounts of tea, coffee or milk make it harder to take in.",
           ("bp", "anaemia"), (NHS_BP, NHS_ANAEMIA)),
    Remedy("water", "💧", "Plenty of water through the day",
           "Keep a filled bottle where it's easy to see.",
           "The NHS advises plenty of fluids for constipation and for a cough.",
           ("constipation", "cough"), (NHS_CONSTIPATION, NHS_COUGH),
           cautions=(Caution(("heart failure",), FLUID_LIMIT, AHA_FLUIDS),
                     Caution(("kidney",), FLUID_LIMIT, NIH_KIDNEY))),

    # Diabetes
    Remedy("fruit", "🍎", "Whole fruit, not juice, honey or mithai",
           "Go easy on biscuits and fried snacks too.",
           "Honey and fruit juice count as the kind of sugar to cut down on, even though they're "
           "natural. The sugar in whole fruit doesn't.",
           ("diabetes",), (NHS_SUGAR, NHS_DIABETES),
           cautions=(
               Caution(("medicines that can drop sugar",), "still keep juice or sweets within "
                       "reach: they're what brings low blood sugar back up.", NHS_LOW_SUGAR,
                       "tip"),
               KIDNEY_FOOD,
           )),
    Remedy("karela", "🥒", "Karela (bitter gourd) juice",
           "Never in place of a diabetes medicine.",
           "Often suggested for blood sugar, but the evidence is limited and of low quality.",
           ("diabetes",), (MSK_KARELA,), popular=True,
           cautions=(
               Caution(("diabetes medicines",), "karela may add to its effect, so blood sugar "
                       "could drop too low.", MSK_KARELA),
               Caution(("kidney",), "serious kidney injury has been reported after bitter gourd "
                       "extracts.", MSK_KARELA, "avoid"),
           ),
           foods=("karela", "bitter gourd", "bitter melon")),
    Remedy("methi", "🌱", "Methi (fenugreek) seeds",
           "The amounts used in cooking are believed to be safe.",
           "Often suggested for blood sugar. It may help a little, but many of the studies "
           "weren't good ones.",
           ("diabetes",), (NIH_METHI,), popular=True,
           cautions=(Caution(("diabetes medicines",), "large doses may cause a harmful drop in "
                             "blood sugar.", NIH_METHI),),
           foods=("methi", "fenugreek")),

    # High blood pressure
    Remedy("salt", "🧂", "Less than a teaspoon of salt a day",
           "Count the salt already in pickle, papad, namkeen and packet food.",
           "WHO advises adults to stay under 5 g a day, because too much salt raises blood "
           "pressure.",
           ("bp",), (WHO_SALT, NHS_BP)),
    Remedy("low_sodium_salt", "🥄", "Low-sodium salt in place of normal salt",
           "Ask the doctor before switching. It has potassium in it, which is risky with weak "
           "kidneys and some blood pressure tablets.",
           "WHO suggests it for adults who use table salt, because it cuts sodium.",
           ("bp",), (WHO_SALT,), ask_first=True,
           cautions=(
               Caution(("kidney",), "weak kidneys can't clear the extra potassium well.",
                       NIH_KIDNEY, "avoid"),
               Caution(("medicines that raise potassium",), "this medicine can already raise "
                       "potassium, and this salt adds more.", NHS_LOSARTAN),
           )),

    # High cholesterol
    Remedy("fats", "🧈", "Less ghee, butter and cream",
           "Cut down on cakes, biscuits and food made with palm or coconut oil too.",
           "The NHS lists all of these as foods to eat less of with high cholesterol.",
           ("cholesterol",), (NHS_CHOLESTEROL,)),
    Remedy("nuts", "🥜", "Nuts and seeds as the snack",
           "Plain ones without salt, in place of fried snacks.",
           "The NHS lists them as foods to eat more of with high cholesterol.",
           ("cholesterol",), (NHS_CHOLESTEROL,), cautions=(KIDNEY_FOOD,),
           foods=("nut", "nuts", "peanut", "peanuts", "groundnut", "groundnuts", "almond",
                  "almonds", "cashew", "cashews", "walnut", "walnuts", "pistachio",
                  "pistachios", "sesame", "til", "seeds")),
    Remedy("garlic", "🧄", "Lahsun (garlic)",
           "Garlic in cooking is food. Garlic tablets are a supplement, so ask before starting "
           "them.",
           "Often suggested for cholesterol and blood pressure. Garlic supplements may lower "
           "them a little.",
           ("cholesterol", "bp"), (NIH_GARLIC,), popular=True,
           cautions=(Caution(("blood thinners",), "garlic supplements may add to the risk of "
                             "bleeding.", NIH_GARLIC),),
           foods=("garlic", "lahsun", "lehsun")),

    # Acidity
    Remedy("small_meals", "🍽️", "Smaller meals, more often",
           "Leave out the foods that set it off, often coffee, tomatoes, chocolate and fatty or "
           "spicy food.",
           "The NHS advises this for heartburn.",
           ("acidity",), (NHS_HEARTBURN,)),
    Remedy("early_dinner", "🌙", "Dinner 3 to 4 hours before bed",
           "Plan the evening so the last meal is well before lying down.",
           "The NHS advises not eating in the 3 or 4 hours before bed.",
           ("acidity",), (NHS_HEARTBURN,),
           cautions=(Caution(("medicines that can drop sugar",), "a late or missed meal can drop "
                             "blood sugar, so ask before changing meal times.", NHS_LOW_SUGAR),)),
    Remedy("raise_bed", "🛏️", "Raise the head of the bed by 10 to 20 cm",
           "Put bricks, wood or books under the legs at the head end. Extra pillows can make it "
           "worse.",
           "Keeping the chest and head above the waist helps relieve heartburn.",
           ("acidity",), (NHS_HEARTBURN,)),

    # Constipation
    Remedy("isabgol", "🥛", "Isabgol (psyllium husk)",
           "Stir it into at least 150 ml of water and drink it after a meal, not at bedtime. Keep "
           "it 30 minutes away from other medicines.",
           "The NHS lists it as a medicine for constipation. It can take 2 to 3 days to work "
           "fully.",
           ("constipation",), (NHS_ISABGOL,),
           cautions=(
               Caution(("swallowing", "blocked bowel"), "it isn't safe with swallowing problems "
                       "or a blocked bowel.", NHS_ISABGOL, "avoid"),
               Caution(("insulin",), "the insulin dose may need changing if isabgol is taken with "
                       "meals.", NHS_ISABGOL),
               Caution(("thyroid tablets",), "the two may not mix well.", NHS_ISABGOL),
               Caution(("strong painkillers",), "the two may not mix well.", NHS_ISABGOL),
           ),
           foods=("isabgol", "psyllium", "ispaghula")),
    Remedy("fibre", "🥣", "More fibre, a little at a time",
           "Add oats or wheat bran, and whole fruit such as apples.",
           "The NHS advises raising fibre gradually for constipation.",
           ("constipation",), (NHS_CONSTIPATION,), cautions=(KIDNEY_FOOD,),
           foods=("oats", "wheat", "gluten")),
    Remedy("toilet", "🚽", "Same toilet time each day, feet on a low stool",
           "Give it time, and don't put it off when the urge comes.",
           "The NHS says a low stool can make it easier to go.",
           ("constipation",), (NHS_CONSTIPATION,)),

    # Joint pain
    Remedy("packs", "♨️", "A warm or cold pack on the sore joint",
           "A hot-water bottle filled with warm or cold water works. Wrap it in a towel.",
           "It relieves the pain of osteoarthritis for some people.",
           ("joints",), (NHS_JOINTS,),
           cautions=(Caution(("diabetes", "diabetes medicines"), "diabetes can dull the feeling "
                             "in the feet, so a burn can go unnoticed. Never put a hot pack on "
                             "the feet.", NIH_FEET),)),
    Remedy("shoes", "👟", "Cushioned shoes, and a stick on the other side",
           "Hold the stick in the hand opposite the sore leg, so it takes some of the weight.",
           "Soft soles take some of the pressure off the leg joints.",
           ("joints",), (NHS_JOINTS,)),
    Remedy("haldi", "🧡", "Haldi (turmeric)",
           "This is about capsules and large daily amounts, not the pinch in cooking. Avoid "
           "“high absorption” curcumin: it may harm the liver.",
           "Often suggested for joint pain. Early studies on knee arthritis are positive, but "
           "better ones are needed.",
           ("joints",), (NIH_HALDI,), popular=True,
           cautions=(
               Caution(("blood thinners",), "turmeric may add to the risk of bleeding.",
                       MSK_HALDI),
               Caution(("liver",), "some curcumin products may harm the liver.", NIH_HALDI,
                       "avoid"),
               Caution(("acidity",), "it can cause acid reflux.", NIH_HALDI),
           ),
           foods=("turmeric", "haldi", "curcumin")),

    # Low iron
    Remedy("greens", "🥬", "Palak, methi leaves, rajma and chana",
           "Add dark green leaves and pulses to the day's meals.",
           "The NHS advises both when iron is low.",
           ("anaemia",), (NHS_ANAEMIA,),
           cautions=(
               Caution(("warfarin",), "leafy greens can change how it works, so ask before "
                       "eating more or less of them.", NHS_WARFARIN),
               KIDNEY_FOOD,
           ),
           foods=("spinach", "palak", "beans", "rajma", "chickpea", "chickpeas", "chana")),

    # Underactive thyroid
    Remedy("thyroid_gap", "⏰", "First chai 30 to 60 minutes after the thyroid tablet",
           "Take the tablet with water on an empty stomach, then wait before breakfast, chai, "
           "coffee or any other medicine.",
           "That's how the NHS says to take levothyroxine. If the doctor said something else, "
           "follow the doctor.",
           ("thyroid",), (NHS_THYROXINE,)),

    # Cough
    Remedy("lemon_honey", "🍋", "Warm lemon and honey water",
           "Half a lemon in a mug of boiled water, with 1 to 2 teaspoons of honey.",
           "It can work like a cough syrup, though the evidence is limited.",
           ("cough",), (NHS_COUGH,),
           cautions=(Caution(("diabetes", "diabetes medicines"), "honey counts as sugar. Try it "
                             "without the honey.", NHS_SUGAR),),
           foods=("honey", "lemon")),
    Remedy("mulethi", "🍵", "Mulethi (liquorice)",
           "Look for it on the label of kadha, herbal tea and cough syrup. It may be listed as "
           "yashtimadhu.",
           "Often taken for a cough or sore throat, but there isn't enough good evidence for any "
           "condition.",
           ("cough",), (NIH_MULETHI,), popular=True,
           cautions=(Caution(("bp", "heart failure", "kidney", "blood pressure medicines"),
                             "even small amounts have been linked to severe side effects in people "
                             "with high blood pressure, heart or kidney problems.", NIH_MULETHI,
                             "avoid"),),
           foods=("mulethi", "liquorice", "licorice")),

    # Popular, but for none of these diagnoses: shown only when it's risky for this parent.
    Remedy("ashwagandha", "🌿", "Ashwagandha",
           "Its long-term safety isn't known.",
           "Often taken for stress and sleep, where it may help. There isn't enough evidence for "
           "diabetes.",
           (), (NIH_ASHWAGANDHA,), popular=True,
           cautions=(
               Caution(("thyroid", "overactive thyroid", "thyroid tablets"), "it isn't "
                       "recommended for people with a thyroid problem.", NIH_ASHWAGANDHA, "avoid"),
               Caution(("liver",), "it has been linked to liver injury, though rarely.",
                       NIH_ASHWAGANDHA, "avoid"),
               Caution(("diabetes medicines",), "the two might affect each other.",
                       NIH_ASHWAGANDHA),
               Caution(("blood pressure medicines",), "the two might affect each other.",
                       NIH_ASHWAGANDHA),
           ),
           foods=("ashwagandha",)),
)
