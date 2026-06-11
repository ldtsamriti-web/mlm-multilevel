from mlm_multilevel.bonus.car_bonus import process_monthly_car_bonus
from mlm_multilevel.bonus.contest_bonus import process_contest_bonus
from mlm_multilevel.bonus.fast_start_bonus import sweep_fast_start_bonuses
from mlm_multilevel.bonus.generation_bonus import process_monthly_generation_bonus
from mlm_multilevel.bonus.lifestyle_bonus import process_monthly_lifestyle_bonus


def process_monthly_bonuses():
    """Scheduled monthly: run all recurring bonus calculations.

    Order matters — generation bonus should run before matching so that
    generation commissions can also trigger matching bonuses in the same
    cycle.
    """
    process_monthly_car_bonus()
    process_monthly_lifestyle_bonus()
    process_monthly_generation_bonus()
    process_contest_bonus()


def process_daily_bonuses():
    """Scheduled daily: sweep for Fast Start bonus eligibility.

    Fast Start bonuses are time-windowed so they need to be checked more
    frequently than monthly.
    """
    sweep_fast_start_bonuses()
