from config import HOME_BASE
from tools.geo import haversine_km, inside_geofence
from tools.billing import rental_bill
from tools.fuel import fuel_check


def test_lahore_to_gujranwala_is_about_73_km():
    d = haversine_km(31.5204, 74.3587, *HOME_BASE)
    assert 65 < d < 80


def test_geofence():
    assert inside_geofence(*HOME_BASE)
    assert not inside_geofence(33.5, 74.19)  # ~150 km north


def test_bill():
    # 2 din, 500 km (100 extra), 2 ghante late, 10 litre kam
    b = rental_bill(2, 500, 2, 10)
    assert b == {"rent": 12000, "extra_km": 2000, "late_fee": 1000,
                 "fuel_refill": 2650, "total": 17650}


def test_fuel_normal_and_theft():
    assert fuel_check(40, 15, 300, 12)["suspicious"] is False  # 25 L used, 25 expected
    assert fuel_check(40, 5, 300, 12)["suspicious"] is True    # 35 L used, 10 L gap
