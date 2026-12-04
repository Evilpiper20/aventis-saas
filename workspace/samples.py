from datetime import date

from .models import Document, Job

# All customers and job references are fictional. Dates are fixed for repeatable demos.
ROUTES = [
    ("Karachi", "Jebel Ali", "Juniper Looms", "export", "FCL", "in_transit", 12),
    ("Ningbo", "Karachi", "Cedar Coil Works", "import", "FCL", "booked", 19),
    ("Genoa", "Port Qasim", "Marble Kite Trading", "import", "LCL", "arrived", 3),
    ("Port Qasim", "Hamburg", "Mallow Textiles", "export", "LCL", "booked", 22),
    ("Singapore", "Karachi", "Saffron Gauge Supply", "import", "LCL", "in_transit", 14),
    ("Karachi", "Mombasa", "Indigo Finch Paper", "export", "FCL", "arrived", 1),
    ("Colombo", "Jebel Ali", "North Pier Ceramics", "export", "LCL", "in_transit", 10),
    ("Busan", "Colombo", "Silver Palm Goods", "import", "FCL", "booked", 24),
    ("Salalah", "Colombo", "Brass Cloud Tools", "import", "LCL", "arrived", 4),
    ("Colombo", "Genoa", "Hollow Reed Mills", "export", "FCL", "booked", 17),
    ("Shanghai", "Colombo", "Amber Sill Supply", "import", "FCL", "in_transit", 11),
    ("Colombo", "Melbourne", "Copper Petal Home", "export", "LCL", "arrived", 2),
]


def sample_job(company, reference, route):
    origin, destination, customer, direction, load_type, status, day = route
    job, created = Job.objects.get_or_create(
        company=company,
        reference=reference,
        defaults={
            "origin": origin,
            "destination": destination,
            "customer": customer,
            "direction": direction,
            "load_type": load_type,
            "status": status,
            "eta": date(2026, 12, day),
            "is_sample": True,
        },
    )
    if created:
        Document.objects.create(
            job=job,
            title="Sample booking summary",
            body=(
                f"FICTIONAL SAMPLE — Booking summary\n\nCompany: {company.name}\nJob: {reference}\n"
                f"Customer: {customer}\nRoute: {origin} to {destination}\nLoad: {load_type}\n"
                f"Estimate: {job.eta.isoformat()} (sample data)\n"
            ),
        )
    return job
