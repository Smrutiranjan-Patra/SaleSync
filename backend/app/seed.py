"""Demo data. Runs at container start and does nothing if users already exist."""

from decimal import Decimal

from sqlalchemy import select

from app.core.config import settings
from app.core.database import SessionLocal
from app.core.security import hash_password
from app.models import Customer, MovementType, Product, Role, StockMovement, User

USERS = [
    ("admin@example.com", "Asha Admin", "Admin@123", Role.admin),
    ("manager@example.com", "Manoj Manager", "Manager@123", Role.manager),
    ("sales@example.com", "Sneha Sales", "Sales@123", Role.sales),
    ("sales2@example.com", "Rahul Sales", "Sales@123", Role.sales),
]

PRODUCTS = [
    ("LAP-001", "Business Laptop 14\"", "Intel i7, 16GB RAM, 512GB SSD", "68500.00", 25, 5),
    ("LAP-002", "Ultrabook 13\"", "Lightweight, 16GB RAM, 1TB SSD", "92000.00", 8, 3),
    ("MON-024", "24\" IPS Monitor", "Full HD, HDMI + DisplayPort", "11200.00", 40, 10),
    ("MON-027", "27\" 4K Monitor", "USB-C, height adjustable", "28900.00", 12, 5),
    ("KEY-101", "Mechanical Keyboard", "Brown switches, backlit", "4200.00", 60, 15),
    ("MOU-201", "Wireless Mouse", "Ergonomic, silent clicks", "1350.00", 120, 30),
    ("HDS-301", "Noise-Cancelling Headset", "Bluetooth + USB dongle", "7800.00", 9, 10),
    ("DOC-401", "USB-C Docking Station", "Dual display, 100W PD", "15600.00", 6, 8),
    ("PRN-501", "Laser Printer", "Duplex, Wi-Fi", "18400.00", 4, 5),
    ("CAB-601", "HDMI Cable 2m", "4K 60Hz", "450.00", 300, 50),
]

CUSTOMERS = [
    ("Acme Traders Pvt Ltd", "purchase@acmetraders.example.com", "+91 98450 11111", "12 MG Road, Bengaluru"),
    ("Blue Ocean Retail", "orders@blueocean.example.com", "+91 99000 22222", "45 Park Street, Kolkata"),
    ("Sunrise Hospitals", "it@sunrisehospitals.example.com", "+91 98111 33333", "8 Banjara Hills, Hyderabad"),
    ("Green Leaf Schools", "admin@greenleaf.example.com", "+91 97300 44444", "21 FC Road, Pune"),
    ("Metro Logistics", "procurement@metrologistics.example.com", "+91 98200 55555", "3 Andheri East, Mumbai"),
]


def seed() -> None:
    with SessionLocal() as db:
        if db.scalar(select(User.id).limit(1)):
            print("Seed skipped: data already present.")
            return

        if not settings.seed_demo_data:
            _seed_initial_admin(db)
            return

        users = [
            User(email=email, full_name=name, hashed_password=hash_password(pw), role=role)
            for email, name, pw, role in USERS
        ]
        db.add_all(users)
        admin = users[0]

        for sku, name, desc, price, stock, reorder in PRODUCTS:
            product = Product(
                sku=sku, name=name, description=desc, price=Decimal(price), stock_qty=stock, reorder_level=reorder
            )
            db.add(product)
            db.add(
                StockMovement(
                    product=product,
                    movement_type=MovementType.INITIAL,
                    quantity_change=stock,
                    balance_after=stock,
                    note="Opening stock",
                    created_by=admin,
                )
            )

        db.add_all(Customer(name=n, email=e, phone=p, address=a) for n, e, p, a in CUSTOMERS)
        db.commit()
        print(f"Seeded demo data: {len(USERS)} users, {len(PRODUCTS)} products, {len(CUSTOMERS)} customers.")


def _seed_initial_admin(db) -> None:
    email, password = settings.initial_admin_email.strip().lower(), settings.initial_admin_password
    if not email or len(password) < 8:
        print(
            "Demo data is off and no initial admin is configured. Set INITIAL_ADMIN_EMAIL and "
            "INITIAL_ADMIN_PASSWORD (8+ characters) to create the first admin account."
        )
        return
    db.add(User(email=email, full_name="Administrator", hashed_password=hash_password(password), role=Role.admin))
    db.commit()
    print(f"Created initial admin {email}.")


if __name__ == "__main__":
    seed()
