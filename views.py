from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.db.models import Sum, Q
from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.forms import AuthenticationForm
from django.conf import settings
from .models import Product, Category, Order, OrderItem, Customer
from .cart import Cart
from .forms import UserRegisterForm
from django.utils import timezone
from datetime import timedelta

# ------------------------------
# Authentication
# ------------------------------
def register_view(request):
    if request.method == 'POST':
        form = UserRegisterForm(request.POST)
        if form.is_valid():
            user = form.save()
            messages.success(request, f'Account created for {user.username}! You can now login.')
            return redirect('login')
    else:
        form = UserRegisterForm()
    return render(request, 'store/register.html', {'form': form})

def login_view(request):
    if request.method == 'POST':
        form = AuthenticationForm(request, data=request.POST)
        if form.is_valid():
            user = authenticate(
                username=form.cleaned_data['username'],
                password=form.cleaned_data['password']
            )
            if user:
                login(request, user)
                return redirect(request.GET.get('next', 'dashboard') if hasattr(user, 'customer') else 'profile_setup')
            else:
                messages.error(request, "Invalid credentials.")
        else:
            messages.error(request, "Invalid username or password.")
    else:
        form = AuthenticationForm()
    return render(request, 'store/login.html', {'form': form})

def logout_view(request):
    logout(request)
    messages.info(request, "You have been logged out.")
    return redirect('home')

@login_required
def profile_setup(request):
    if hasattr(request.user, 'customer'):
        return redirect('dashboard')
    if request.method == 'POST':
        customer = Customer.objects.create(
            user=request.user,
            name=request.POST.get('name'),
            email=request.POST.get('email'),
            phone=request.POST.get('phone'),
            address=request.POST.get('address')
        )
        messages.success(request, "Profile created successfully!")
        return redirect('dashboard')
    return render(request, 'store/profile_setup.html')

# ------------------------------
# Dashboard
# ------------------------------
@login_required
def dashboard(request):
    if not request.user.is_staff:
        if hasattr(request.user, 'customer'):
            orders = Order.objects.filter(customer=request.user.customer).order_by('-created_at')[:5]
            return render(request, 'store/dashboard.html', {'orders': orders, 'customer': request.user.customer})
        return redirect('profile_setup')

    total_sales = Order.objects.filter(complete=True).aggregate(Sum('total_amount'))['total_amount__sum'] or 0
    recent_orders = Order.objects.filter(complete=True).order_by('-created_at')[:10]

    category_sales = Category.objects.annotate(
        total_sales=Sum('products__orderitem__quantity',
                       filter=Q(products__orderitem__order__complete=True))
    ).values('name', 'total_sales')

    top_products = Product.objects.annotate(
        total_sold=Sum('orderitem__quantity',
                      filter=Q(orderitem__order__complete=True))
    ).order_by('-total_sold')[:5]

    top_customers = Customer.objects.annotate(
    total_spent=Sum('orders__total_amount', filter=Q(orders__complete=True))
).exclude(total_spent=None).order_by('-total_spent')[:5]


    recent_sales = Order.objects.filter(
        complete=True,
        created_at__gte=timezone.now() - timedelta(days=30)
    ).aggregate(Sum('total_amount'))['total_amount__sum'] or 0

    return render(request, 'store/dashboard.html', {
        'total_sales': total_sales,
        'recent_orders': recent_orders,
        'category_sales': category_sales,
        'top_products': top_products,
        'top_customers': top_customers,
        'recent_sales': recent_sales,
    })

# ------------------------------
# Products
# ------------------------------
def home(request):
    return render(request, 'store/home.html', {
        'products': Product.objects.all()[:8],
        'categories': Category.objects.all()
    })

def product_list(request, category_slug=None):
    category = get_object_or_404(Category, slug=category_slug) if category_slug else None
    products = Product.objects.filter(category=category) if category else Product.objects.all()
    return render(request, 'store/product_list.html', {'products': products, 'category': category})

def product_detail(request, pk):
    return render(request, 'store/product_detail.html', {'product': get_object_or_404(Product, pk=pk)})

def category_products(request, category_slug):
    category = get_object_or_404(Category, slug=category_slug)
    return render(request, 'store/category_products.html', {
        'category': category,
        'products': Product.objects.filter(category=category)
    })

def search(request):
    query = request.GET.get('q', '')
    results = Product.objects.filter(
        Q(name__icontains=query) | Q(description__icontains=query) | Q(category__name__icontains=query)
    ) if query else []
    return render(request, 'store/search_results.html', {'query': query, 'results': results})

# ------------------------------
# Cart
# ------------------------------
def add_to_cart(request, product_id):
    cart = Cart(request)
    product = get_object_or_404(Product, id=product_id)
    if product.stock > 0:
        cart.add(product_id)
        messages.success(request, f"{product.name} added to cart!")
    else:
        messages.error(request, f"Sorry, {product.name} is out of stock.")
    return redirect('cart')

def remove_from_cart(request, product_id):
    cart = Cart(request)
    product = get_object_or_404(Product, id=product_id)
    cart.remove(product_id)
    messages.info(request, f"{product.name} removed from cart.")
    return redirect('cart')

def cart_detail(request):
    return render(request, 'store/cart.html', {'cart': Cart(request)})

# ------------------------------
# Checkout
# ------------------------------
@login_required
def checkout(request):
    cart = Cart(request)
    if len(cart) == 0:
        messages.warning(request, "Your cart is empty.")
        return redirect('cart')

    if not hasattr(request.user, 'customer'):
        messages.error(request, "Please complete your profile before checkout.")
        return redirect('profile_setup')

    customer = request.user.customer
    if request.method == 'POST':
        name = request.POST.get('name', '').strip() or customer.name
        email = request.POST.get('email', '').strip() or customer.email
        phone = request.POST.get('phone', '').strip() or customer.phone
        address = request.POST.get('address', '').strip() or customer.address

        customer.name, customer.email, customer.phone, customer.address = name, email, phone, address
        customer.save()

        # Create order FIRST
        order = Order.objects.create(
            customer=customer,
            total_amount=cart.get_total_price(),
            status='PENDING',
            mode='ONLINE'
        )

        # Add items after saving order
        for item in cart:
            OrderItem.objects.create(
                order=order,
                product=item['product'],
                quantity=item['quantity'],
                price_at_sale=item['price']
            )
            product = item['product']
            product.stock -= item['quantity']
            product.save()

        order.complete = True
        order.save()
        cart.clear()

        messages.success(request, f"Order placed successfully! Order ID: #{order.id}")
        return render(request, 'store/checkout_success.html', {'order': order})

    return render(request, 'store/checkout.html', {'cart': cart, 'customer': customer})

@login_required
def order_invoice(request, order_id):
    return render(request, 'store/order_invoice.html', {
        'order': get_object_or_404(Order, id=order_id, customer=request.user.customer)
    })
