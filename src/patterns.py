from abc import ABC, abstractmethod
from typing import TYPE_CHECKING

if TYPE_CHECKING:
  from controllers import (
      AuthController,
      ModerationController,
      PlayerController,
      ReviewController,
      TourController,
  )
  from model import Marker, Panorama, Review
  from repository import TourRepositoryInterface, UserRepositoryInterface


class RatingStrategy(ABC):

  @abstractmethod
  def calculate(self, reviews: list["Review"]) -> float:
    pass


class SimpleAverageStrategy(RatingStrategy):

  def calculate(self, reviews: list["Review"]) -> float:
    if not reviews:
      return 5.0
    return round(sum(r.rating for r in reviews) / len(reviews), 1)


class WeightedRatingStrategy(RatingStrategy):

  def __init__(self, base_rating: float = 5.0, min_votes: int = 2):
    self.base_rating = base_rating
    self.min_votes = min_votes

  def calculate(self, reviews: list["Review"]) -> float:
    if not reviews:
      return self.base_rating
    v = len(reviews)
    r = sum(rev.rating for rev in reviews) / v
    weighted = (v / (v + self.min_votes)) * r + (
        self.min_votes / (v + self.min_votes)
    ) * self.base_rating
    return round(weighted, 1)


class Command(ABC):

  @abstractmethod
  def execute(self) -> None:
    pass

  @abstractmethod
  def undo(self) -> None:
    pass


class AddPanoramaCommand(Command):

  def __init__(self, panoramas: list["Panorama"], new_pano: "Panorama"):
    self.panoramas = panoramas
    self.new_pano = new_pano

  def execute(self) -> None:
    self.panoramas.append(self.new_pano)

  def undo(self) -> None:
    if self.new_pano in self.panoramas:
      self.panoramas.remove(self.new_pano)


class AddMarkerCommand(Command):

  def __init__(self, panorama: "Panorama", marker: "Marker"):
    self.panorama = panorama
    self.marker = marker

  def execute(self) -> None:
    self.panorama.markers.append(self.marker)

  def undo(self) -> None:
    if self.marker in self.panorama.markers:
      self.panorama.markers.remove(self.marker)


class RemoveMarkerCommand(Command):

  def __init__(self, panorama: "Panorama", marker: "Marker"):
    self.panorama = panorama
    self.marker = marker
    self.index = panorama.markers.index(marker)

  def execute(self) -> None:
    if self.marker in self.panorama.markers:
      self.panorama.markers.remove(self.marker)

  def undo(self) -> None:
    self.panorama.markers.insert(self.index, self.marker)


class UpdateMarkerCommand(Command):

  def __init__(
      self,
      marker: "Marker",
      new_text: str,
      new_yaw: float | None = None,
      new_pitch: float | None = None,
  ):
    self.marker = marker
    self.old_text = marker.text
    self.old_yaw = marker.yaw
    self.old_pitch = marker.pitch
    self.new_text = new_text
    self.new_yaw = new_yaw if new_yaw is not None else marker.yaw
    self.new_pitch = new_pitch if new_pitch is not None else marker.pitch

  def execute(self) -> None:
    self.marker.text = self.new_text
    self.marker.yaw = self.new_yaw
    self.marker.pitch = self.new_pitch

  def undo(self) -> None:
    self.marker.text = self.old_text
    self.marker.yaw = self.old_yaw
    self.marker.pitch = self.old_pitch


class AttachAudioCommand(Command):

  def __init__(self, panorama: "Panorama"):
    self.panorama = panorama
    self.old_state = panorama.has_audio

  def execute(self) -> None:
    self.panorama.has_audio = True

  def undo(self) -> None:
    self.panorama.has_audio = self.old_state


class CommandHistory:

  def __init__(self):
    self._history: list[Command] = []

  def execute_command(self, cmd: Command) -> None:
    cmd.execute()
    self._history.append(cmd)

  def undo_last(self) -> bool:
    if not self._history:
      return False
    cmd = self._history.pop()
    cmd.undo()
    return True


class ControllerFactory:

  def __init__(
      self,
      user_repo: "UserRepositoryInterface",
      tour_repo: "TourRepositoryInterface",
  ):
    self.user_repo = user_repo
    self.tour_repo = tour_repo

  def create_auth_controller(self) -> "AuthController":
    from controllers import AuthController
    return AuthController(self.user_repo)

  def create_tour_controller(self) -> "TourController":
    from controllers import TourController
    return TourController(self.tour_repo)

  def create_moderation_controller(
      self, tour_ctrl: "TourController"
  ) -> "ModerationController":
    from controllers import ModerationController
    return ModerationController(tour_ctrl)

  def create_review_controller(self) -> "ReviewController":
    from controllers import ReviewController
    return ReviewController(self.tour_repo)

  def create_player_controller(self) -> "PlayerController":
    from controllers import PlayerController
    return PlayerController()
