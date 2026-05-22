from datetime import datetime

from sqlalchemy import extract, func, select
from sqlalchemy.orm import Session

from app.models import Client, Ticket, TicketStatus


def upsert_client(
    session: Session,
    telegram_id: int,
    name: str,
    username: str | None,
) -> Client:
    client = session.scalar(select(Client).where(Client.telegram_id == telegram_id))
    if client is None:
        client = Client(telegram_id=telegram_id, name=name, username=username)
        session.add(client)
    else:
        client.name = name
        client.username = username
    session.commit()
    return client


def get_client_by_telegram_id(session: Session, telegram_id: int) -> Client | None:
    return session.scalar(select(Client).where(Client.telegram_id == telegram_id))


def update_client_site(session: Session, client: Client, site_url: str) -> Client:
    client.site_url = site_url
    session.commit()
    session.refresh(client)
    return client


def create_ticket(
    session: Session,
    client: Client,
    title: str,
    description: str,
    category: str | None = None,
    subcategory: str | None = None,
    photo_file_id: str | None = None,
) -> Ticket:
    ticket = Ticket(
        client_id=client.id,
        title=title,
        description=description,
        category=category,
        subcategory=subcategory,
        photo_file_id=photo_file_id,
    )
    session.add(ticket)
    session.commit()
    session.refresh(ticket)
    return ticket


def attach_group_message(
    session: Session,
    ticket_id: int,
    chat_id: int,
    message_id: int,
) -> Ticket | None:
    ticket = session.get(Ticket, ticket_id)
    if ticket is None:
        return None
    ticket.group_chat_id = chat_id
    ticket.group_message_id = message_id
    session.commit()
    return ticket


def take_ticket(
    session: Session,
    ticket_id: int,
    specialist_id: int,
    specialist_name: str,
) -> Ticket | None:
    ticket = session.get(Ticket, ticket_id)
    if ticket is None or ticket.status != TicketStatus.NEW:
        return ticket
    ticket.status = TicketStatus.IN_PROGRESS
    ticket.assigned_to_id = specialist_id
    ticket.assigned_to_name = specialist_name
    ticket.taken_at = datetime.utcnow()
    session.commit()
    session.refresh(ticket)
    return ticket


def complete_ticket(session: Session, ticket_id: int, comment: str) -> Ticket | None:
    ticket = session.get(Ticket, ticket_id)
    if ticket is None or ticket.status == TicketStatus.DONE:
        return ticket
    ticket.status = TicketStatus.DONE
    ticket.done_comment = comment
    ticket.done_at = datetime.utcnow()
    session.commit()
    session.refresh(ticket)
    return ticket


def get_ticket(session: Session, ticket_id: int) -> Ticket | None:
    return session.get(Ticket, ticket_id)


def list_tickets(session: Session) -> list[Ticket]:
    return list(
        session.scalars(
            select(Ticket).join(Ticket.client).order_by(Ticket.created_at.desc())
        )
    )


def list_clients(session: Session) -> list[Client]:
    return list(session.scalars(select(Client).order_by(Client.created_at.desc())))


def monthly_ticket_stats(session: Session, year: int, month: int):
    return session.execute(
        select(Client.name, func.count(Ticket.id))
        .join(Ticket, Ticket.client_id == Client.id)
        .where(extract("year", Ticket.created_at) == year)
        .where(extract("month", Ticket.created_at) == month)
        .group_by(Client.id)
        .order_by(func.count(Ticket.id).desc())
    ).all()


def monthly_category_stats(session: Session, year: int, month: int):
    return session.execute(
        select(Ticket.category, func.count(Ticket.id))
        .where(extract("year", Ticket.created_at) == year)
        .where(extract("month", Ticket.created_at) == month)
        .where(Ticket.category.is_not(None))
        .group_by(Ticket.category)
        .order_by(func.count(Ticket.id).desc())
    ).all()


def monthly_subcategory_stats(session: Session, year: int, month: int):
    return session.execute(
        select(Ticket.subcategory, func.count(Ticket.id))
        .where(extract("year", Ticket.created_at) == year)
        .where(extract("month", Ticket.created_at) == month)
        .where(Ticket.subcategory.is_not(None))
        .group_by(Ticket.subcategory)
        .order_by(func.count(Ticket.id).desc())
    ).all()