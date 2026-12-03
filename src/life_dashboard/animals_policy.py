"""PRP profile fields, rating guides, and original 50/35/15 scoring policy.

Derived from the unchanged reference files in resources/prp source code.
Integer weight coefficients sum to 480; scores retain four decimal places.
"""
from decimal import Decimal
from fractions import Fraction

DETAIL_FIELDS = ('Scientific Name',
 'Area of Origin',
 'Lifespan',
 'Size',
 'Diet',
 'Active Period',
 'Habitat Footprint',
 'Social Requirements',
 'Average CBB Cost',
 'Average Setup Cost',
 'Average Monthly Cost',
 'Average Daily Time',
 'Pros',
 'Cons')

METRICS = ('Availability',
 'Expense',
 'Environmental Control',
 'Required Space',
 'Dietary Complexity',
 'Time Commitment',
 'Vet Availability',
 'Hardiness',
 'Intelligence',
 'Handling',
 'Bonding',
 'Danger',
 'Destructiveness',
 'Noise',
 'Odor',
 'Cleanliness',
 'Activity',
 'Coolness',
 'Corey',
 'Kathryn')

SCORE_GROUPS = (('Priority (50%)', 40, ('Availability', 'Expense', 'Activity', 'Coolness', 'Corey', 'Kathryn')),
 ('Secondary (35%)',
  21,
  ('Environmental Control',
   'Time Commitment',
   'Hardiness',
   'Handling',
   'Bonding',
   'Danger',
   'Destructiveness',
   'Odor')),
 ('Other (15%)',
  12,
  ('Required Space',
   'Dietary Complexity',
   'Vet Availability',
   'Intelligence',
   'Noise',
   'Cleanliness')))

SCALE_GUIDES = {'Availability': '5: Ubiquitous.\n4: Common.\n3: Uncommon.\n2: Rare.\n1: Scarce.',
 'Expense': '5: Negligible.\n4: Affordable.\n3: Moderate.\n2: Pricey.\n1: Exorbitant.',
 'Environmental Control': '5: Ambient.\n'
                          '4: Supplemental.\n'
                          '3: Regulated.\n'
                          '2: Dynamic.\n'
                          '1: Simulated.',
 'Required Space': '5: Desktop.\n4: Compact.\n3: Substantial.\n2: Room-Sized.\n1: Free-Roam.',
 'Dietary Complexity': '5: Commercial.\n4: Fresh.\n3: Live.\n2: Specialized.\n1: Restricted.',
 'Time Commitment': '5: Negligible.\n4: Low.\n3: Moderate.\n2: High.\n1: Exhausting.',
 'Vet Availability': '5: Universal.\n4: Standard.\n3: Exotic.\n2: Specialized.\n1: Restricted.',
 'Hardiness': '5: Indestructible.\n4: Resilient.\n3: Adaptive.\n2: Sensitive.\n1: Fragile.',
 'Intelligence': '5: Genius.\n4: Clever.\n3: Aware.\n2: Instinctive.\n1: Reflexive.',
 'Handling': '5: Affectionate.\n4: Docile.\n3: Manageable.\n2: Fragile.\n1: Hands-Off.',
 'Bonding': '5: Devoted.\n4: Affectionate.\n3: Responsive.\n2: Tolerant.\n1: Indifferent.',
 'Danger': '5: Harmless.\n4: Minor.\n3: Painful.\n2: Severe.\n1: Fatal.',
 'Destructiveness': '5: Non-Destructive.\n4: Minor.\n3: Moderate.\n2: Severe.\n1: Ruinous.',
 'Noise': '5: Silent.\n4: Muted.\n3: Audible.\n2: Loud.\n1: Deafening.',
 'Odor': '5: Odorless.\n4: Faint.\n3: Noticeable.\n2: Strong.\n1: Overwhelming.',
 'Cleanliness': '5: Spotless.\n4: Tidy.\n3: Manageable.\n2: Messy.\n1: Chaotic.',
 'Activity': '5: Diurnal.\n4: Crepuscular.\n3: Nocturnal.\n2: Fossorial.\n1: Sedentary.',
 'Coolness': '5: Phenomenal.\n4: Fascinating.\n3: Captivating.\n2: Modest.\n1: Ordinary.',
 'Corey': '5: Dream.\n4: Desired.\n3: Interested.\n2: Indifferent.\n1: Pass.',
 'Kathryn': '5: Adored.\n4: Welcomed.\n3: Approved.\n2: Tolerated.\n1: Forbidden.'}

CSV_FIELDS = ('Name',
 'Scientific Name',
 'Area of Origin',
 'Lifespan',
 'Size',
 'Diet',
 'Active Period',
 'Habitat Footprint',
 'Social Requirements',
 'Average CBB Cost',
 'Average Setup Cost',
 'Average Monthly Cost',
 'Average Daily Time',
 'Pros',
 'Cons',
 'Availability',
 'Expense',
 'Environmental Control',
 'Required Space',
 'Dietary Complexity',
 'Time Commitment',
 'Vet Availability',
 'Hardiness',
 'Intelligence',
 'Handling',
 'Bonding',
 'Danger',
 'Destructiveness',
 'Noise',
 'Odor',
 'Cleanliness',
 'Activity',
 'Coolness',
 'Corey',
 'Kathryn',
 'Overall Score',
 'Source Group',
 'Source Type')

def normalize_scores(scores):
    if not isinstance(scores,dict) or set(scores)!=set(METRICS):
        raise ValueError('Rate all 20 traits from 1.00 through 5.00.')
    result={}
    for name in METRICS:
        try:
            number=Decimal(str(scores[name]))
            if not number.is_finite() or not 1<=number<=5:raise ValueError
        except (ValueError,ArithmeticError):
            raise ValueError(f'{name} must be a finite score from 1.00 through 5.00.') from None
        result[name]=str(number)
    return result


def overall_score(scores):
    """Return integer ten-thousandths using exact weights and half-even rounding."""
    scores=normalize_scores(scores)
    total=sum(Fraction(scores[name])*coefficient
              for _,coefficient,names in SCORE_GROUPS for name in names)
    return round(total*Fraction(10000,480))
