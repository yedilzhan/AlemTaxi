# Модель «как есть» (код, коммит 0306278, 02.12.2026)

## Вывод class_map.py

Команда:

```
python tools/class_map.py tariffs/models.py drivers/models.py rides/models.py tariffs/services.py drivers/services.py rides/services.py tariffs/views.py drivers/views.py rides/views.py
```

```
== Классы моделей: 3 ==
Tariff  tariffs/models.py:6
  поля (4): name, base_price, rate_per_km, is_active
  связи: нет
  методы поведения (0): нет
Driver  drivers/models.py:6
  поля (6): name, car, plate, lat, lon, is_free
  связи: нет
  методы поведения (0): нет
Ride  rides/models.py:9
  поля (10): phone, tariff, driver, pickup_lat, pickup_lon, dropoff_lat, dropoff_lon, status, created_at, expires_at
  связи: tariff→Tariff (*..1), driver→Driver (*..1)
  методы поведения (0): нет

== Функции вне классов, работающие с полями моделей ==
drivers/services.py:66 occupy()
  меняет:    Driver.is_free
drivers/services.py:75 release()
  меняет:    Driver.is_free
rides/services.py:69 expire_rides()
  меняет:    Ride.status
rides/services.py:115 _can_move()
  проверяет: Ride.status
rides/services.py:120 _move()
  меняет:    Ride.status
rides/services.py:128 pay()
  проверяет: Ride.status
rides/services.py:142 cancel()
  проверяет: Ride.status

== Подсказки ==
АНЕМИЧНЫЙ КЛАСС  Tariff: 4 полей, 0 методов поведения
АНЕМИЧНЫЙ КЛАСС  Driver: 6 полей, 0 методов поведения
АНЕМИЧНЫЙ КЛАСС  Ride: 10 полей, 0 методов поведения
МЕНЯЮТ СНАРУЖИ   Driver.is_free: 2 функц. — occupy, release
МЕНЯЮТ СНАРУЖИ   Ride.status: 2 функц. — expire_rides, _move
```

Доработок скрипта не потребовалось: приложений три, файлы передаются списком. Скрипт проверен `ruff check tools` и `python -m radon cc -s tools` (V(G) каждой функции не выше 10).

## Диаграмма «как есть»

Команда: `python tools/class_map.py --mermaid tariffs/models.py drivers/models.py rides/models.py`

```mermaid
classDiagram
  class Tariff {
    name
    base_price
    rate_per_km
    is_active
  }
  class Driver {
    name
    car
    plate
    lat
    lon
    is_free
  }
  class Ride {
    phone
    pickup_lat
    pickup_lon
    dropoff_lat
    dropoff_lon
    status
    created_at
    expires_at
  }
  Ride "*" --> "1" Tariff : tariff
  Ride "*" --> "1" Driver : driver
```

## Ручные проверки (git grep)

G1. Константы правил БП-05 и БП-01:

```
git grep -n -E 'SESSION_MINUTES|AREA_LAT|AREA_LON|AVG_SPEED_KMH' -- rides/services.py drivers/services.py
```

```
rides/services.py:14:SESSION_MINUTES = 10  # БП-05: заявка ждёт оплаты 10 минут
rides/services.py:109:                expires_at=timezone.now() + timedelta(minutes=SESSION_MINUTES),
drivers/services.py:10:AREA_LAT_MIN, AREA_LAT_MAX = 50.9, 51.4
drivers/services.py:11:AREA_LON_MIN, AREA_LON_MAX = 71.1, 71.8
drivers/services.py:13:AVG_SPEED_KMH = 30  # средняя скорость подачи, по ней считается eta_min
drivers/services.py:28:        AREA_LAT_MIN <= lat <= AREA_LAT_MAX and AREA_LON_MIN <= lon <= AREA_LON_MAX
drivers/services.py:60:            "eta_min": max(1, ceil(km / AVG_SPEED_KMH * 60)),
```

G2. Набор активных статусов:

```
git grep -n -E 'ACTIVE|Status\.SEARCHING|Status\.PAID|status__in|"searching"' -- rides/models.py rides/services.py rides/views.py
```

```
rides/models.py:13:        SEARCHING = "searching", "Поиск"
rides/models.py:18:    ACTIVE = [Status.SEARCHING, Status.PAID]  # статусы активной поездки
rides/models.py:32:        "Статус", max_length=10, choices=Status, default=Status.SEARCHING
rides/models.py:45:                condition=models.Q(status__in=["searching", "paid"]),
rides/services.py:19:    Ride.Status.SEARCHING: {
rides/services.py:20:        Ride.Status.PAID,
rides/services.py:73:            status=Ride.Status.SEARCHING, expires_at__lt=timezone.now()
rides/services.py:98:            if Ride.objects.filter(phone=phone, status__in=Ride.ACTIVE).exists():
rides/services.py:134:    if not _can_move(ride, Ride.Status.PAID):
rides/services.py:138:    _move(ride, Ride.Status.PAID)
rides/services.py:146:    if ride.status == Ride.Status.PAID:
```

G3. Переключатели по статусу:

```
git grep -n -E 'status ==|status !=|status in|status not in' -- rides/services.py rides/views.py
```

```
rides/services.py:117:    return new_status in TRANSITIONS.get(ride.status, set())
rides/services.py:132:    if ride.status == Ride.Status.EXPIRED:
rides/services.py:146:    if ride.status == Ride.Status.PAID:
```

G4. Пары координат в сигнатурах:

```
git grep -n -E '^def .*(lat|lon)' -- drivers/services.py rides/services.py
```

```
drivers/services.py:25:def check_coordinates(lat, lon):
drivers/services.py:34:def distance_km(lat1, lon1, lat2, lon2):
drivers/services.py:42:def nearest_free_drivers(lat, lon):
drivers/services.py:52:def search_drivers(lat, lon):
rides/services.py:83:def occupy_nearest_driver(lat, lon):
rides/services.py:91:def create_ride(tariff, phone, pickup_lat, pickup_lon, dropoff_lat, dropoff_lon):
```

## Сложность (radon)

```
python -m radon cc -s -n B config tariffs drivers rides
```

Вывод пуст: функций с V(G) не меньше 6 нет.

## Разбор подсказок скрипта

| Подсказка | Разбор | Настоящее расхождение? |
| --- | --- | --- |
| АНЕМИЧНЫЙ КЛАСС Ride (10 полей) | pay, cancel и истечение живут в rides/services.py, у класса только поля | да (Р-1) |
| АНЕМИЧНЫЙ КЛАСС Driver (6 полей) | занять и освободить водителя делают функции drivers/services.py | да (Р-4) |
| АНЕМИЧНЫЙ КЛАСС Tariff (4 поля) | стоимость считает функция над словарём тарифа | да, мелкое (Р-7) |
| МЕНЯЮТ СНАРУЖИ Ride.status: expire_rides, _move | статус меняют две функции вне класса | да (Р-1) |
| МЕНЯЮТ СНАРУЖИ Driver.is_free: occupy, release | частично оправдано: occupy() — один UPDATE ... WHERE is_free против гонки; в целевой модели эту атомарность сохраняет Driver.occupy() | да (Р-4) |
| ОДНО ПРАВИЛО? — подсказок нет | условия БП-05 стоят не в сравнениях, а в запросе filter(), скрипт их не видит; ручной поиск (G1, G2) показал разнесение правила | скрипт промолчал, расхождение найдено вручную (Р-2, Р-3) |
