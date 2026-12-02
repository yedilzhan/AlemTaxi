# Целевая диаграмма классов UC-01

```mermaid
classDiagram
  direction LR
  class Ride {
    +phone: str
    +status: RideStatus
    +pickup: GeoPoint
    +dropoff: GeoPoint
    +created_at: datetime
    +expires_at: datetime
    +is_expired(now) bool
    +expire()
    +pay(now, gateway, token)
    +cancel()
  }
  class RideStatus {
    <<enumeration>>
    SEARCHING
    PAID
    CANCELLED
    EXPIRED
    +is_active() bool
    +can_change_to(new) bool
  }
  class Driver {
    +name: str
    +car: str
    +plate: str
    +position: GeoPoint
    +is_free: bool
    +occupy() bool
    +release()
    +distance_to(point) float
  }
  class Tariff {
    +name: str
    +base_price: int
    +rate_per_km: int
    +is_active: bool
    +price_for(distance_km) int
  }
  class GeoPoint {
    <<value>>
    +lat: float
    +lon: float
    +distance_to(other) float
  }
  class ServiceArea {
    <<value>>
    +lat_min: float
    +lat_max: float
    +lon_min: float
    +lon_max: float
    +contains(point) bool
  }
  class Dispatcher {
    <<service>>
    +area: ServiceArea
    +find_drivers(point) list~Driver~
    +create_ride(tariff, phone, pickup, dropoff, now) Ride
    +expire_overdue(now)
  }
  Ride "*" --> "1" Tariff : tariff
  Ride "*" --> "1" Driver : driver
  Ride --> "1" RideStatus : status
  Ride *-- "2" GeoPoint : pickup, dropoff
  Driver *-- "1" GeoPoint : position
  ServiceArea ..> GeoPoint : проверяет
  Dispatcher *-- "1" ServiceArea : area
  Dispatcher ..> Ride : создаёт
  Dispatcher ..> Driver : занимает
```

## Пояснения

- GeoPoint и ServiceArea не таблицы: в базе остаются поля lat и lon (Driver) и pickup_lat…dropoff_lon (Ride). В коде эти поля собираются в объект-значение; схема БД и миграции не меняются.
- Dispatcher не хранится в БД: это служба, которая живёт на время запроса. Она нужна, потому что создание поездки и БП-04 затрагивают сразу несколько объектов.
- RideStatus — перечисление с таблицей переходов (models.TextChoices), значения те же, поэтому миграция не нужна. «Поиск» и «Оплачено» — не подклассы Ride: запись не меняет свой класс при смене статуса.
- Иерархия исключений TaxiError и семь наследников остаётся как есть: это правильное наследование («является»), по исключению на правило. Платёжный шлюз — внешняя система и в доменной модели не показан.
