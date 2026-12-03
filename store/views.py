
import uuid
from decimal import Decimal

from django.contrib import messages
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import UserCreationForm, AuthenticationForm
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.http import JsonResponse
from django.shortcuts import render, get_object_or_404, redirect
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from .models import Product, Category, Order, OrderItem, Wishlist
from .forms import CheckoutForm


# -----------------------------------------------
# HOMEPAGE
# -----------------------------------------------

def home(request):

    products = Product.objects.filter(is_available=True)
    categories = Category.objects.all()

    search_query = request.GET.get('q', '').strip()
    selected_category = request.GET.get('category', '')
    sort_by = request.GET.get('sort', '')

    if search_query:
        products = products.filter(
            Q(name__icontains=search_query) |
            Q(description__icontains=search_query)
        )

    if selected_category.isdigit():
        products = products.filter(
            category_id=int(selected_category)
        )

    if sort_by == 'price_low':
        products = products.order_by('price')

    elif sort_by == 'price_high':
        products = products.order_by('-price')

    else:
        products = products.order_by('-created_at')

    wishlist_product_ids = []

    if request.user.is_authenticated:
        wishlist_product_ids = Wishlist.objects.filter(
            user=request.user
        ).values_list('product_id', flat=True)

    return render(request, 'store/home.html', {
        'products': products,
        'categories': categories,
        'search_query': search_query,
        'selected_category': selected_category,
        'sort_by': sort_by,
        'wishlist_product_ids': wishlist_product_ids,
    })


# -----------------------------------------------
# PRODUCT DETAIL
# -----------------------------------------------

def product_detail(request, pk):

    product = get_object_or_404(
        Product,
        pk=pk,
        is_available=True
    )

    return render(
        request,
        'store/product_detail.html',
        {'product': product}
    )


# -----------------------------------------------
# ADD TO CART
# -----------------------------------------------

@require_POST
def add_to_cart(request, pk):

    product = get_object_or_404(
        Product,
        pk=pk,
        is_available=True
    )

    if product.stock < 1:
        messages.error(request, 'This product is out of stock.')
        return redirect('store:product_detail', pk=pk)

    cart = request.session.get('cart', {})

    if not isinstance(cart, dict):
        cart = {}

    product_id = str(product.id)
    current_quantity = cart.get(product_id, 0)

    if type(current_quantity) is not int or current_quantity < 0:
        current_quantity = 0

    if current_quantity >= product.stock:
        messages.error(request, 'Not enough stock available.')

    else:
        cart[product_id] = current_quantity + 1
        request.session['cart'] = cart

        messages.success(
            request,
            'Product added to your cart!'
        )

    return redirect('store:cart')


# -----------------------------------------------
# UPDATE CART
# -----------------------------------------------

@require_POST
def update_cart(request, pk):

    product = get_object_or_404(Product, pk=pk)

    cart = request.session.get('cart', {})

    if not isinstance(cart, dict):
        request.session['cart'] = {}
        messages.error(request, 'Your cart data was invalid.')
        return redirect('store:cart')

    product_id = str(product.id)

    if product_id not in cart:
        messages.error(request, 'Product not found in your cart.')
        return redirect('store:cart')

    action = request.POST.get('action')
    current_quantity = cart[product_id]

    if type(current_quantity) is not int or current_quantity < 1:
        messages.error(request, 'Invalid cart quantity.')
        cart.pop(product_id, None)
        request.session['cart'] = cart
        return redirect('store:cart')

    if action == 'increase':

        if not product.is_available:
            messages.error(request, 'This product is unavailable.')

        elif current_quantity < product.stock:
            cart[product_id] = current_quantity + 1
            messages.success(request, 'Quantity increased.')

        else:
            messages.error(request, 'Maximum available stock reached.')

    elif action == 'decrease':

        if current_quantity > 1:
            cart[product_id] = current_quantity - 1
            messages.success(request, 'Quantity decreased.')

        else:
            del cart[product_id]
            messages.success(request, 'Product removed from your cart.')

    else:
        messages.error(request, 'Invalid cart action.')

    request.session['cart'] = cart

    return redirect('store:cart')


# -----------------------------------------------
# REMOVE FROM CART
# -----------------------------------------------

@require_POST
def remove_from_cart(request, pk):

    cart = request.session.get('cart', {})

    if not isinstance(cart, dict):
        request.session['cart'] = {}
        messages.error(request, 'Your cart data was invalid.')
        return redirect('store:cart')

    product_id = str(pk)

    if product_id in cart:
        del cart[product_id]
        request.session['cart'] = cart

        messages.success(
            request,
            'Product removed from your cart.'
        )

    else:
        messages.error(request, 'Product not found in your cart.')

    return redirect('store:cart')


# -----------------------------------------------
# CART PAGE
# -----------------------------------------------

def cart(request):

    original_cart = request.session.get('cart', {})

    cart_items = []
    total = Decimal('0.00')
    cleaned_cart = {}

    if not isinstance(original_cart, dict):
        original_cart = {}

    for product_id, quantity in original_cart.items():

        product_id = str(product_id)

        # Validate product ID.
        if not product_id.isdigit() or int(product_id) <= 0:
            continue

        # Validate quantity.
        if type(quantity) is not int or quantity <= 0:
            continue

        normalized_id = str(int(product_id))

        # Prevent duplicate product IDs.
        if normalized_id in cleaned_cart:
            continue

        product = Product.objects.filter(
            pk=int(normalized_id),
            is_available=True
        ).first()

        if product is None:
            continue

        cleaned_cart[normalized_id] = quantity

        subtotal = product.price * quantity

        cart_items.append({
            'product': product,
            'quantity': quantity,
            'subtotal': subtotal,
        })

        total += subtotal

    # Save cleaned cart data.
    if cleaned_cart != original_cart:
        request.session['cart'] = cleaned_cart

    return render(request, 'store/cart.html', {
        'cart_items': cart_items,
        'total': total,
    })


# -----------------------------------------------
# REGISTER
# -----------------------------------------------

def register(request):

    if request.user.is_authenticated:
        return redirect('store:home')

    if request.method == 'POST':

        form = UserCreationForm(request.POST)

        if form.is_valid():

            user = form.save()
            login(request, user)

            messages.success(
                request,
                'Your Aivora account has been created successfully!'
            )

            return redirect('store:home')

    else:
        form = UserCreationForm()

    return render(request, 'store/register.html', {
        'form': form
    })




# -----------------------------------------------
# LOGIN
# -----------------------------------------------

def user_login(request):

    if request.user.is_authenticated:
        return redirect('store:home')

    if request.method == 'POST':

        form = AuthenticationForm(
            request,
            data=request.POST
        )

        if form.is_valid():

            user = form.get_user()
            login(request, user)

            messages.success(
                request,
                'Welcome back to Aivora!'
            )

            return redirect('store:home')

    else:
        form = AuthenticationForm()

    return render(request, 'store/login.html', {
        'form': form
    })


# -----------------------------------------------
# LOGOUT
# -----------------------------------------------


@login_required
@require_POST
def user_logout(request):

    logout(request)

    messages.success(
        request,
        'You have been logged out.'
    )

    return redirect('store:home')


# -----------------------------------------------
# USER PROFILE
# -----------------------------------------------

@login_required
def profile(request):

    orders = Order.objects.filter(
        user=request.user
    ).order_by('-created_at')

    return render(request, 'store/profile.html', {
        'orders': orders
    })


# -----------------------------------------------
# CHECKOUT
# -----------------------------------------------

@login_required
def checkout(request):

    if request.method == 'POST':

        form = CheckoutForm(request.POST)

        if form.is_valid():

            checkout_token = form.cleaned_data['checkout_token']

            # Prevent duplicate checkout requests.
            existing_order = Order.objects.filter(
                user=request.user,
                checkout_token=checkout_token
            ).first()

            if existing_order:
                return redirect(
                    'store:order_confirmation',
                    pk=existing_order.id
                )

            cart_data = request.session.get('cart', {})

            if not isinstance(cart_data, dict) or not cart_data:

                messages.error(
                    request,
                    'Your shopping bag is empty or invalid.'
                )

                return redirect('store:cart')

            try:

                validated_cart = {}

                # Validate cart IDs and quantities.
                for product_id, quantity in cart_data.items():

                    product_id = str(product_id)

                    if not product_id.isdigit() or int(product_id) <= 0:
                        raise ValueError('Invalid product ID in your cart.')

                    if type(quantity) is not int or quantity <= 0:
                        raise ValueError('Invalid cart quantity.')

                    normalized_id = str(int(product_id))

                    if normalized_id in validated_cart:
                        raise ValueError('Duplicate product in your cart.')

                    validated_cart[normalized_id] = quantity

                products = []
                total = Decimal('0.00')

                with transaction.atomic():

                    # Lock products in consistent order.
                    for product_id in sorted(validated_cart, key=int):

                        quantity = validated_cart[product_id]

                        try:
                            product = Product.objects.select_for_update().get(
                                pk=int(product_id)
                            )

                        except Product.DoesNotExist:
                            messages.error(
                                request,
                                'A product in your bag no longer exists.'
                            )
                            return redirect('store:cart')

                        if not product.is_available:
                            messages.error(
                                request,
                                f'{product.name} is no longer available.'
                            )
                            return redirect('store:cart')

                        if quantity > product.stock:
                            messages.error(
                                request,
                                f'Insufficient stock for {product.name}.'
                            )
                            return redirect('store:cart')

                        total += product.price * quantity
                        products.append((product, quantity))

                    # Create order.
                    order = Order.objects.create(
                        user=request.user,
                        checkout_token=checkout_token,
                        full_name=form.cleaned_data['full_name'],
                        email=form.cleaned_data['email'],
                        phone=form.cleaned_data['phone'],
                        address=form.cleaned_data['address'],
                        city=form.cleaned_data['city'],
                        state=form.cleaned_data['state'],
                        postal_code=form.cleaned_data['postal_code'],
                        total_amount=total
                    )

                    # Create order items and update stock.
                    for product, quantity in products:

                        OrderItem.objects.create(
                            order=order,
                            product=product,
                            product_name=product.name,
                            price=product.price,
                            quantity=quantity
                        )

                        product.stock -= quantity
                        product.save(update_fields=['stock'])

            except ValueError as error:

                messages.error(request, str(error))
                return redirect('store:cart')

            except IntegrityError:

                # Handle duplicate checkout safely.
                existing_order = Order.objects.filter(
                    user=request.user,
                    checkout_token=checkout_token
                ).first()

                if existing_order:
                    return redirect(
                        'store:order_confirmation',
                        pk=existing_order.id
                    )

                raise

            # Clear cart only after successful order.
            request.session['cart'] = {}

            messages.success(
                request,
                f'Your order #{order.id} has been placed successfully!'
            )

            return redirect(
                'store:order_confirmation',
                pk=order.id
            )

    else:

        form = CheckoutForm(initial={
            'checkout_token': uuid.uuid4()
        })

    # Prepare checkout summary.
    cart_data = request.session.get('cart', {})

    cart_items = []
    total = Decimal('0.00')

    if isinstance(cart_data, dict):

        for product_id, quantity in cart_data.items():

            product_id = str(product_id)

            if not product_id.isdigit() or int(product_id) <= 0:
                continue

            if type(quantity) is not int or quantity <= 0:
                continue

            product = Product.objects.filter(
                pk=int(product_id),
                is_available=True
            ).first()

            if product:

                subtotal = product.price * quantity

                cart_items.append({
                    'product': product,
                    'quantity': quantity,
                    'subtotal': subtotal,
                })

                total += subtotal

    return render(request, 'store/checkout.html', {
        'form': form,
        'cart_items': cart_items,
        'total': total,
    })


# -----------------------------------------------
# ORDER CONFIRMATION
# -----------------------------------------------

@login_required
def order_confirmation(request, pk):

    order = get_object_or_404(
        Order,
        pk=pk,
        user=request.user
    )

    return render(
        request,
        'store/order_confirmation.html',
        {'order': order}
    )


# -----------------------------------------------
# ORDER DETAIL / TRACKING
# -----------------------------------------------

@login_required
def order_detail(request, pk):

    order = get_object_or_404(
        Order,
        pk=pk,
        user=request.user
    )

    status_steps = [
        ('pending', 'Pending'),
        ('processing', 'Processing'),
        ('shipped', 'Shipped'),
        ('delivered', 'Delivered'),
    ]

    current_index = next(
        (
            index
            for index, (value, label) in enumerate(status_steps)
            if value == order.status
        ),
        -1
    )

    tracking_steps = [
        {
            'label': label,
            'completed': index < current_index,
            'current': index == current_index,
        }
        for index, (value, label) in enumerate(status_steps)
    ]

    return render(
        request,
        'store/order_detail.html',
        {
            'order': order,
            'tracking_steps': tracking_steps,
        }
    )


# -----------------------------------------------
# ADD / TOGGLE WISHLIST
# -----------------------------------------------

@login_required
@require_POST
def add_to_wishlist(request, pk):

    product = get_object_or_404(
        Product,
        pk=pk,
        is_available=True
    )

    if request.headers.get('x-requested-with') == 'XMLHttpRequest':

        wishlist_item = Wishlist.objects.filter(
            user=request.user,
            product=product
        ).first()

        if wishlist_item:

            wishlist_item.delete()

            return JsonResponse({
                'success': True,
                'action': 'removed',
                'message': 'Removed from wishlist'
            })

        Wishlist.objects.get_or_create(
            user=request.user,
            product=product
        )

        return JsonResponse({
            'success': True,
            'action': 'added',
            'message': 'Added to wishlist'
        })

    Wishlist.objects.get_or_create(
        user=request.user,
        product=product
    )

    messages.success(
        request,
        'Product added to wishlist.'
    )

    next_url = request.POST.get('next', '')

    if not url_has_allowed_host_and_scheme(
        next_url,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure()
    ):
        next_url = reverse('store:home')

    return redirect(next_url)


# -----------------------------------------------
# REMOVE FROM WISHLIST
# -----------------------------------------------

@login_required
@require_POST
def remove_from_wishlist(request, pk):

    wishlist_item = get_object_or_404(
        Wishlist,
        pk=pk,
        user=request.user
    )

    product_name = wishlist_item.product.name
    wishlist_item.delete()

    messages.success(
        request,
        f'{product_name} removed from your wishlist.'
    )

    return redirect('store:wishlist')


# -----------------------------------------------
# WISHLIST PAGE
# -----------------------------------------------

@login_required
def wishlist(request):

    wishlist_items = Wishlist.objects.filter(
        user=request.user
    ).select_related('product', 'product__category')

    return render(request, 'store/wishlist.html', {
        'wishlist_items': wishlist_items
    })
