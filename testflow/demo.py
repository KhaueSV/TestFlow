"""A small checkout application used as a repeatable test fixture."""

import re
import secrets

from flask import Flask, abort, flash, redirect, render_template, request, session, url_for

PRODUCTS = {
    "cafe": {"name": "Café em grãos", "detail": "Torra média · 250 g", "price": 3490},
    "filtro": {"name": "Filtro de papel", "detail": "Pacote com 40 unidades", "price": 1890},
    "caneca": {"name": "Caneca de cerâmica", "detail": "Esmaltada · 300 ml", "price": 2590},
}


def brl(cents):
    reais, remainder = divmod(cents, 100)
    return f"R$ {reais:,}".replace(",", ".") + f",{remainder:02d}"


def create_demo(scenario="normal"):
    if scenario not in {"normal", "regressao"}:
        raise ValueError("Cenário de demonstração inválido.")
    app = Flask(__name__)
    app.config.update(
        SECRET_KEY=secrets.token_hex(32),
        SESSION_COOKIE_NAME="testflow_demo",
        SESSION_COOKIE_SAMESITE="Strict",
        MAX_CONTENT_LENGTH=4096,
    )
    app.add_template_filter(brl)

    def cart_rows():
        return [
            {"sku": sku, "name": PRODUCTS[sku]["name"], "quantity": quantity,
             "subtotal": PRODUCTS[sku]["price"] * quantity}
            for sku, quantity in session.get("cart", {}).items()
        ]

    @app.context_processor
    def cart_counter():
        return {"cart_count": sum(session.get("cart", {}).values())}

    @app.get("/")
    def catalog():
        return render_template("catalog.html", products=PRODUCTS)

    @app.post("/adicionar/<sku>")
    def add(sku):
        quantity = request.form.get("quantidade", type=int)
        if sku not in PRODUCTS:
            abort(404)
        if quantity is None or not 1 <= quantity <= 9:
            abort(400)
        cart = session.get("cart", {})
        cart[sku] = min(9, cart.get(sku, 0) + quantity)
        session["cart"] = cart
        return redirect(url_for("cart"), code=303)

    @app.post("/remover/<sku>")
    def remove(sku):
        cart = session.get("cart", {})
        cart.pop(sku, None)
        session["cart"] = cart
        return redirect(url_for("cart"), code=303)

    @app.get("/carrinho")
    def cart():
        rows = cart_rows()
        return render_template("cart.html", rows=rows, total=sum(row["subtotal"] for row in rows))

    @app.route("/finalizar", methods=["GET", "POST"])
    def checkout():
        rows = cart_rows()
        if not rows:
            flash("Adicione um produto ao carrinho para finalizar a compra.")
            return redirect(url_for("cart"), code=303)
        total = sum(row["subtotal"] for row in rows)
        if request.method == "GET":
            return render_template("checkout.html", total=total, name="", email="", error=None)
        name = request.form.get("nome", "").strip()
        email = request.form.get("email", "").strip()
        if len(name) not in range(2, 81) or not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email) or len(email) > 254:
            return render_template(
                "checkout.html", total=total, name=name, email=email,
                error="Informe um nome com pelo menos 2 caracteres e um e-mail válido.",
            ), 422
        # Deliberate regression for the portfolio demo: the confirmation adds a fee.
        confirmed_total = total + 500 if scenario == "regressao" else total
        session["last_order"] = {"name": name, "total": confirmed_total}
        session.pop("cart", None)
        return redirect(url_for("confirmation"), code=303)

    @app.get("/confirmacao")
    def confirmation():
        order = session.get("last_order")
        if order is None:
            return redirect(url_for("catalog"))
        return render_template("confirmation.html", order=order)

    return app
