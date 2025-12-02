from django.contrib import admin
from django.db.models import Sum
from .models import Product, Category, Order, OrderItem, Customer

class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0
    readonly_fields = ('product', 'quantity', 'price_at_sale', 'subtotal')

@admin.register(Customer)
class CustomerAdmin(admin.ModelAdmin):
    list_display = ('name', 'email', 'phone', 'order_count', 'total_spent')
    search_fields = ('name', 'email', 'phone')
    
    def order_count(self, obj):
        return obj.order_set.count()
    order_count.short_description = 'Total Orders'
    
    def total_spent(self, obj):
        total = obj.order_set.filter(complete=True).aggregate(total=Sum('total_amount'))['total'] or 0
        return f"${total:.2f}"
    total_spent.short_description = 'Total Spent'

@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ('name', 'category', 'cost_price', 'sale_price', 'stock', 'profit_margin')
    list_editable = ('cost_price', 'sale_price', 'stock')
    list_filter = ('category', 'created_at')
    search_fields = ('name', 'description')
    readonly_fields = ('profit_margin', 'created_at', 'updated_at')
    
    def profit_margin(self, obj):
        return f"{obj.profit_margin()}%"
    profit_margin.short_description = 'Profit Margin'

@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ('name', 'product_count')
    
    def product_count(self, obj):
        return obj.products.count()
    product_count.short_description = 'Products'

@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    inlines = [OrderItemInline]
    list_display = ('id', 'customer', 'created_at', 'total_amount', 'status', 'mode')
    list_filter = ('status', 'mode', 'created_at')
    search_fields = ('customer__name', 'customer__email')
    readonly_fields = ('created_at', 'total_amount')
    
    def total_amount(self, obj):
        return f"${obj.total_amount}"
    total_amount.short_description = 'Total'

@admin.register(OrderItem)
class OrderItemAdmin(admin.ModelAdmin):
    list_display = ('product', 'order', 'quantity', 'price_at_sale', 'subtotal')
    list_filter = ('date_added',)
    search_fields = ('product__name', 'order__transaction_id')