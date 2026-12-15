from pydantic import BaseModel, ConfigDict


class VenueCreate(BaseModel):
    name: str
    address: str

class EventCreate(BaseModel):
    name: str
    venue_id: int

class SeatCreate(BaseModel):
    section: str
    row: str
    number: int

class VenueResponse(BaseModel):
    id: int
    name: str
    address: str

    model_config = ConfigDict(from_attributes=True)

class EventResponse(BaseModel):
    id: int
    name: str
    venue: VenueResponse
    model_config = ConfigDict(from_attributes=True)

class UserCreate(BaseModel):
    name: str
    email: str
    password: str

class UserResponse(BaseModel):
    id: int
    name: str
    email: str
    role: str

    model_config = ConfigDict(from_attributes=True)

class SeatResponse(BaseModel):
    id: int
    section: str
    row: str
    number: int
    event_id: int

    model_config = ConfigDict(from_attributes=True)

class ReservationCreate(BaseModel):
    event_id: int
    seat_id: int

class ReservationResponse(BaseModel):
    id: int
    user_id: int
    event_id: int
    seat_id: int
    status: str

    model_config = ConfigDict(from_attributes=True)

class UserLogin(BaseModel):
    email: str
    password: str

