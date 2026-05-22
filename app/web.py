from datetime import datetime

from flask import Flask, render_template

from app.config import get_settings
from app.db import SessionLocal
from app.models import TicketStatus
from app.repositories import (
    list_clients,
    list_tickets,
    monthly_category_stats,
    monthly_subcategory_stats,
    monthly_ticket_stats,
)


def create_app() -> Flask:
    settings = get_settings()
    app = Flask(__name__)
    app.config["SECRET_KEY"] = settings.flask_secret_key

    @app.teardown_appcontext
    def cleanup_session(exception=None):
        SessionLocal.remove()

    @app.template_filter("status_label")
    def status_label(status: TicketStatus) -> str:
        return {
            TicketStatus.NEW: "Новий",
            TicketStatus.IN_PROGRESS: "В роботі",
            TicketStatus.DONE: "Виконано",
        }.get(status, str(status))

    @app.template_filter("datetime_label")
    def datetime_label(value):
        if value is None:
            return "-"
        return value.strftime("%d.%m.%Y %H:%M")

    @app.get("/")
    def dashboard():
        session = SessionLocal()
        tickets = list_tickets(session)
        clients = list_clients(session)
        now = datetime.utcnow()
        stats = monthly_ticket_stats(session, now.year, now.month)
        category_stats = monthly_category_stats(session, now.year, now.month)
        subcategory_stats = monthly_subcategory_stats(session, now.year, now.month)

        totals = {
            "tickets": len(tickets),
            "clients": len(clients),
            "new": sum(1 for ticket in tickets if ticket.status == TicketStatus.NEW),
            "in_progress": sum(1 for ticket in tickets if ticket.status == TicketStatus.IN_PROGRESS),
            "done": sum(1 for ticket in tickets if ticket.status == TicketStatus.DONE),
        }

        return render_template(
            "dashboard.html",
            tickets=tickets,
            display_tickets=tickets[:12],
            clients=clients,
            stats=stats,
            category_stats=category_stats,
            subcategory_stats=subcategory_stats,
            totals=totals,
            current_month=now.strftime("%m.%Y"),
        )

    @app.get("/tickets")
    def tickets_page():
        session = SessionLocal()
        tickets = list_tickets(session)
        return render_template("tickets.html", tickets=tickets, display_tickets=tickets)

    @app.get("/clients")
    def clients_page():
        session = SessionLocal()
        return render_template("clients.html", clients=list_clients(session))

    return app


app = create_app()


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)