from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.admin.views.decorators import staff_member_required
from django.db.models import Sum, Count, Q
from .models import Order, OrderItem, Product, Customer

@staff_member_required
def admin_dashboard(request):
    # Sales data
    total_orders = Order.objects.count()
    total_revenue = Order.objects.aggregate(total=Sum('total'))['total'] or 0
    
    # Status counts
    status_counts = Order.objects.values('status').annotate(count=Count('id'))
    
    # Recent orders
    recent_orders = Order.objects.select_related('customer').order_by('-created_at')[:10]
    
    # Low stock products
    low_stock_products = Product.objects.filter(stock__lte=5)[:5]
    
    return render(request, 'store/admin_dashboard.html', {
        'total_orders': total_orders,
        'total_revenue': total_revenue,
        'status_counts': status_counts,
        'recent_orders': recent_orders,
        'low_stock_products': low_stock_products,
    })

@staff_member_required
def order_list(request):
    orders = Order.objects.select_related('customer').prefetch_related('items').order_by('-created_at')
    return render(request, 'store/admin_order_list.html', {'orders': orders})

@staff_member_required
def order_detail(request, order_id):
    order = get_object_or_404(Order.objects.select_related('customer').prefetch_related('items'), id=order_id)
    
    if request.method == 'POST':
        new_status = request.POST.get('status')
        if new_status in dict(Order.ORDER_STATUS):
            order.status = new_status
            order.save()
            return redirect('order_detail', order_id=order_id)
    
    return render(request, 'store/admin_order_detail.html', {'order': order})

@staff_member_required
def customer_list(request):
    customers = Customer.objects.annotate(
        order_count=Count('order'),
        total_spent=Sum('order__total')
    ).order_by('-order_count')
    
    return render(request, 'store/admin_customer_list.html', {'customers': customers})

@staff_member_required
def customer_detail(request, customer_id):
    customer = get_object_or_404(Customer.objects.prefetch_related('order_set__items'), id=customer_id)
    orders = customer.order_set.all().order_by('-created_at')
    
    return render(request, 'store/admin_customer_detail.html', {
        'customer': customer,
        'orders': orders
    })