from decimal import Decimal
from django.db import models
from django.contrib.auth.models import User
from django.utils.text import slugify
from django.utils import timezone

# ----------------------
# Customer Model
# ----------------------
class Customer(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, null=True, blank=True)
    name = models.CharField(max_length=120)
    email = models.EmailField(blank=True, null=True)
    phone = models.CharField(max_length=15, blank=True)
    address = models.TextField(blank=True)

    def __str__(self):
        return self.name


# ----------------------
# Category Model
# ----------------------
class Category(models.Model):
    name = models.CharField(max_length=100, unique=True)
    slug = models.SlugField(max_length=120, unique=True, blank=True, default='')

    class Meta:
        verbose_name_plural = "Categories"

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name


# ----------------------
# Product Model
# ----------------------
class Product(models.Model):
    category = models.ForeignKey(Category, on_delete=models.SET_NULL, null=True, related_name='products')
    name = models.CharField(max_length=200)
    slug = models.SlugField(max_length=200, unique=True, blank=True, default='')
    description = models.TextField(blank=True, null=True)
    price = models.DecimalField(max_digits=10, decimal_places=2, default=0.00)
    cost_price = models.DecimalField(max_digits=10, decimal_places=2, default=0.00)
    sale_price = models.DecimalField(max_digits=10, decimal_places=2, default=0.00)
    digital = models.BooleanField(default=False)
    stock = models.PositiveIntegerField(default=0)
    image = models.ImageField(upload_to='products/', blank=True, null=True)
    created_at = models.DateTimeField(default=timezone.now, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.name

    def profit(self):
        if self.sale_price is None or self.cost_price is None:
            return Decimal("0.00")
        return self.sale_price - self.cost_price

    def profit_margin(self):
        if not self.cost_price or not self.sale_price:
            return 0
        if self.cost_price > 0:
            return round(((self.sale_price - self.cost_price) / self.cost_price) * 100, 2)
        return 0

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)


# ----------------------
# Order and OrderItem Models
# ----------------------
ORDER_STATUS = [
    ("PENDING", "Pending"),
    ("CONFIRMED", "Confirmed"),
    ("DELIVERED", "Delivered"),
    ("CANCELLED", "Cancelled"),
]

ORDER_MODE = [
    ("POS", "POS"),
    ("ONLINE", "Online"),
]

class Order(models.Model):
    customer = models.ForeignKey(Customer, on_delete=models.SET_NULL, null=True, blank=True, related_name='orders')
    created_at = models.DateTimeField(default=timezone.now, db_index=True)
    status = models.CharField(max_length=10, choices=ORDER_STATUS, default="PENDING")
    mode = models.CharField(max_length=10, choices=ORDER_MODE, default="POS")
    note = models.CharField(max_length=200, blank=True)
    total_amount = models.DecimalField(max_digits=10, decimal_places=2, default=0.00)
    complete = models.BooleanField(default=False)
    transaction_id = models.CharField(max_length=100, null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"Order #{self.id} - {self.status}"

    @property
    def total(self):
        return sum(item.subtotal for item in self.items.all())

    def save(self, *args, **kwargs):
        # Auto-update total_amount before saving
        if self.pk:  # Only recalc total if order already exists (prevents recursion)
            self.total_amount = self.total
        super().save(*args, **kwargs)


class OrderItem(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="items")
    product = models.ForeignKey(Product, on_delete=models.SET_NULL, null=True)
    quantity = models.PositiveIntegerField(default=1)
    price_at_sale = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("0.00"))
    date_added = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Order Item"
        verbose_name_plural = "Order Items"

    def __str__(self):
        return f"{self.product.name if self.product else 'Unknown'} × {self.quantity}"

    @property
    def subtotal(self):
        return (self.price_at_sale or Decimal("0.00")) * self.quantity

    def save(self, *args, **kwargs):
        if not self.price_at_sale and self.product:
            self.price_at_sale = self.product.sale_price or self.product.price
        super().save(*args, **kwargs)
