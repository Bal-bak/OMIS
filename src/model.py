from abc import ABC
from datetime import datetime

from patterns import RatingStrategy, SimpleAverageStrategy


class User(ABC):

  def __init__(self, user_id: str, role: str, password: str = "123456"):
    self.id = user_id
    self.role = role
    self.password = password


class Guide(User):

  def __init__(self, user_id: str, password: str = "123456"):
    super().__init__(user_id, "Гид", password)


class Moderator(User):

  def __init__(self, user_id: str, password: str = "123456"):
    super().__init__(user_id, "Модератор", password)


class Traveler(User):

  def __init__(self, user_id: str, password: str = "123456"):
    super().__init__(user_id, "Путешественник", password)


class Marker:
  """Интерактивная точка на панораме."""

  def __init__(
      self,
      text: str = "Историческая справка об объекте...",
      yaw: float = 45.0,
      pitch: float = 0.15,
      marker_id: int | None = None,
  ):
    self.id = marker_id
    self.text = text
    self.yaw = yaw
    # Нормированная вертикальная координата: 0 — верх, 1 — низ.
    self.pitch = pitch


class Panorama:

  def __init__(
      self,
      title: str = "Панорама 360°",
      marker_text: str = "Историческая справка об объекте...",
      has_audio: bool = True,
      file_url: str = "storage/panoramas/default_360.jpg",
      marker_yaw: float = 45.0,
      marker_pitch: float = 0.15,
      markers: list[Marker] | None = None,
      pano_id: int | None = None,
  ):
    self.id = pano_id
    self.title = title
    self.has_audio = has_audio
    self.file_url = file_url
    self.markers = (
        list(markers)
        if markers is not None
        else [Marker(marker_text, marker_yaw, marker_pitch)]
    )

  @property
  def marker_text(self) -> str:
    return self.markers[0].text if self.markers else ""

  @marker_text.setter
  def marker_text(self, value: str) -> None:
    if self.markers:
      self.markers[0].text = value
    else:
      self.markers.append(Marker(value))

  @property
  def marker_yaw(self) -> float:
    return self.markers[0].yaw if self.markers else 45.0

  @marker_yaw.setter
  def marker_yaw(self, value: float) -> None:
    if self.markers:
      self.markers[0].yaw = value
    else:
      self.markers.append(Marker(yaw=value))

  @property
  def marker_pitch(self) -> float:
    return self.markers[0].pitch if self.markers else 0.15

  @marker_pitch.setter
  def marker_pitch(self, value: float) -> None:
    if self.markers:
      self.markers[0].pitch = value
    else:
      self.markers.append(Marker(pitch=value))


class Review:

  def __init__(self, author: Traveler, rating: int, text: str = ""):
    self.author = author
    self.rating = rating
    self.text = text


class Tour:

  def __init__(
      self,
      tour_id: str,
      title: str,
      description: str,
      author: Guide,
      status: str = "ON_MODERATION",
      category: str = "Замки",
      country: str = "Шотландия",
      city: str = "Эдинбург",
      price: str = "Бесплатно",
      submitted_date: str | None = None,
      panoramas: list[Panorama] | None = None,
      moderation_comment: str = "",
      rating_strategy: RatingStrategy | None = None,
  ):
    self.id = tour_id
    self.title = title
    self.description = description
    self.author = author
    self.status = status
    self.category = category
    self.country = country
    self.city = city
    self.price = price
    self.submitted_date = submitted_date or datetime.now().strftime("%d.%m.%Y")
    self.moderation_comment = moderation_comment
    self.rating_strategy: RatingStrategy = (
        rating_strategy or SimpleAverageStrategy()
    )
    self.panoramas: list[Panorama] = (
        panoramas
        if panoramas is not None
        else [
            Panorama(
                "Локация 1: Внутренний двор",
                "Этот замок был построен в XIII веке...",
                True,
                "storage/panoramas/courtyard.jpg",
                45.0,
            ),
            Panorama(
                "Локация 2: Главный зал",
                "Здесь проходили королевские приёмы и рыцарские турниры.",
                True,
                "storage/panoramas/hall.jpg",
                120.0,
            ),
        ]
    )
    self.reviews: list[Review] = []

  def set_rating_strategy(self, strategy: RatingStrategy) -> None:
    self.rating_strategy = strategy

  def get_average_rating(self) -> float:
    return self.rating_strategy.calculate(self.reviews)
