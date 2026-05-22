from app.models import Ticket, TicketStatus


STATUS_LABELS = {
    TicketStatus.NEW: "Новий",
    TicketStatus.IN_PROGRESS: "В роботі",
    TicketStatus.DONE: "Виконано",
}


def ticket_group_text(ticket: Ticket) -> str:
    specialist = ticket.assigned_to_name or "ще ніхто"
    return (
        f"Тікет #{ticket.id}\n"
        f"Статус: {STATUS_LABELS[ticket.status]}\n"
        f"Клієнт: {ticket.client.name}"
        f"{f' (@{ticket.client.username})' if ticket.client.username else ''}\n"
        f"Сайт: {ticket.client.site_url or 'не вказано'}\n"
        f"Категорія: {ticket.category or 'не вказано'}\n"
        f"Тип звернення: {ticket.subcategory or 'не вказано'}\n"
        f"Відповідальний: {specialist}\n\n"
        f"Тема: {ticket.title}\n"
        f"Опис:\n{ticket.description}\n\n"
        f"Фото: {'додано' if ticket.photo_file_id else 'немає'}"
    )


def client_ticket_created_text(ticket: Ticket) -> str:
    return (
        f"Тікет #{ticket.id} створено.\n"
        "Ми передали його технічним спеціалістам і повідомимо, коли його візьмуть у роботу."
    )


def client_ticket_taken_text(ticket: Ticket) -> str:
    return (
        f"Тікет #{ticket.id} взято в роботу.\n"
        f"Відповідальний спеціаліст: {ticket.assigned_to_name}."
    )


def client_ticket_done_text(ticket: Ticket) -> str:
    return (
        f"Тікет #{ticket.id} виконано.\n\n"
        f"Коментар спеціаліста:\n{ticket.done_comment}"
    )