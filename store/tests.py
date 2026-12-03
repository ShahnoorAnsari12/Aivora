
import uuid
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse

from .models import Category, Product, Wishlist, Order, OrderItem


User = get_user_model()


class WishlistToggleTests(TestCase):

    def setUp(self):
        self.user = User.objects.create_user(
            username="wishlist_test_user",
            password="TestPassword123!"
        )

        self.category = Category.objects.create(name="Test Category")

        self.product = Product.objects.create(
            category=self.category,
            name="Test Product",
            description="A product used for testing.",
            price=Decimal("499.00"),
            stock=5,
            is_available=True
        )

        self.url = reverse(
            "store:add_to_wishlist",
            args=[self.product.pk]
        )

        self.client.force_login(self.user)

    def test_ajax_request_adds_product_to_wishlist(self):
        response = self.client.post(
            self.url,
            HTTP_X_REQUESTED_WITH="XMLHttpRequest"
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["action"], "added")
        self.assertTrue(
            Wishlist.objects.filter(
                user=self.user,
                product=self.product
            ).exists()
        )

    def test_ajax_request_removes_product_from_wishlist(self):
        Wishlist.objects.create(
            user=self.user,
            product=self.product
        )

        response = self.client.post(
            self.url,
            HTTP_X_REQUESTED_WITH="XMLHttpRequest"
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["action"], "removed")
        self.assertFalse(
            Wishlist.objects.filter(
                user=self.user,
                product=self.product
            ).exists()
        )

    def test_wishlist_toggle_requires_login(self):
        self.client.logout()

        response = self.client.post(
            self.url,
            HTTP_X_REQUESTED_WITH="XMLHttpRequest"
        )

        self.assertEqual(response.status_code, 302)
        self.assertFalse(
            Wishlist.objects.filter(product=self.product).exists()
        )


class CartTests(TestCase):

    def setUp(self):
        self.category = Category.objects.create(
            name="Cart Test Category"
        )

        self.product = Product.objects.create(
            category=self.category,
            name="Cart Test Product",
            description="A product used for cart tests.",
            price=Decimal("499.00"),
            stock=3,
            is_available=True
        )

    def test_add_to_cart_adds_one_item(self):
        response = self.client.post(
            reverse("store:add_to_cart", args=[self.product.pk])
        )

        self.assertEqual(response.status_code, 302)
        self.assertEqual(
            self.client.session["cart"][str(self.product.pk)],
            1
        )

    def test_add_to_cart_does_not_exceed_stock(self):
        session = self.client.session
        session["cart"] = {str(self.product.pk): 3}
        session.save()

        self.client.post(
            reverse("store:add_to_cart", args=[self.product.pk])
        )

        self.assertEqual(
            self.client.session["cart"][str(self.product.pk)],
            3
        )

    def test_add_to_cart_recovers_from_non_dictionary_cart(self):
        session = self.client.session
        session["cart"] = ["invalid", "cart"]
        session.save()

        response = self.client.post(
            reverse("store:add_to_cart", args=[self.product.pk])
        )

        self.assertEqual(response.status_code, 302)
        self.assertEqual(
            self.client.session["cart"],
            {str(self.product.pk): 1}
        )

    def test_add_to_cart_recovers_from_invalid_existing_quantity(self):
        session = self.client.session
        session["cart"] = {str(self.product.pk): "invalid"}
        session.save()

        response = self.client.post(
            reverse("store:add_to_cart", args=[self.product.pk])
        )

        self.assertEqual(response.status_code, 302)
        self.assertEqual(
            self.client.session["cart"][str(self.product.pk)],
            1
        )

    def test_update_cart_increases_quantity_within_stock(self):
        session = self.client.session
        session["cart"] = {str(self.product.pk): 1}
        session.save()

        response = self.client.post(
            reverse("store:update_cart", args=[self.product.pk]),
            {"action": "increase"}
        )

        self.assertEqual(response.status_code, 302)
        self.assertEqual(
            self.client.session["cart"][str(self.product.pk)],
            2
        )

    def test_update_cart_decreases_quantity(self):
        session = self.client.session
        session["cart"] = {str(self.product.pk): 2}
        session.save()

        self.client.post(
            reverse("store:update_cart", args=[self.product.pk]),
            {"action": "decrease"}
        )

        self.assertEqual(
            self.client.session["cart"][str(self.product.pk)],
            1
        )

    def test_decreasing_quantity_from_one_removes_item(self):
        session = self.client.session
        session["cart"] = {str(self.product.pk): 1}
        session.save()

        self.client.post(
            reverse("store:update_cart", args=[self.product.pk]),
            {"action": "decrease"}
        )

        self.assertNotIn(
            str(self.product.pk),
            self.client.session["cart"]
        )

    def test_update_cart_handles_non_dictionary_cart(self):
        session = self.client.session
        session["cart"] = ["invalid", "cart"]
        session.save()

        response = self.client.post(
            reverse("store:update_cart", args=[self.product.pk]),
            {"action": "increase"}
        )

        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.client.session["cart"], {})

    def test_remove_from_cart_removes_item(self):
        session = self.client.session
        session["cart"] = {str(self.product.pk): 2}
        session.save()

        response = self.client.post(
            reverse("store:remove_from_cart", args=[self.product.pk])
        )

        self.assertEqual(response.status_code, 302)
        self.assertNotIn(
            str(self.product.pk),
            self.client.session["cart"]
        )

    def test_cart_removes_invalid_product_id(self):
        session = self.client.session
        session["cart"] = {"invalid-id": 2}
        session.save()

        response = self.client.get(reverse("store:cart"))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.client.session["cart"], {})

    def test_cart_removes_invalid_quantity(self):
        session = self.client.session
        session["cart"] = {str(self.product.pk): "invalid"}
        session.save()

        response = self.client.get(reverse("store:cart"))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.client.session["cart"], {})

    def test_cart_removes_zero_quantity(self):
        session = self.client.session
        session["cart"] = {str(self.product.pk): 0}
        session.save()

        response = self.client.get(reverse("store:cart"))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.client.session["cart"], {})


class CheckoutTests(TestCase):

    def setUp(self):
        self.user = User.objects.create_user(
            username="checkout_test_user",
            password="TestPassword123!"
        )
        self.client.force_login(self.user)

        self.category = Category.objects.create(
            name="Checkout Test Category"
        )

        self.product = Product.objects.create(
            category=self.category,
            name="Checkout Test Product",
            description="A product used for checkout tests.",
            price=Decimal("499.00"),
            stock=5,
            is_available=True
        )

        session = self.client.session
        session["cart"] = {str(self.product.pk): 2}
        session.save()

        self.checkout_url = reverse("store:checkout")

        self.checkout_data = {
            "checkout_token": str(uuid.uuid4()),
            "full_name": "Test Customer",
            "email": "customer@example.com",
            "phone": "9876543210",
            "address": "123 Test Street",
            "city": "Mumbai",
            "state": "Maharashtra",
            "postal_code": "400001",
        }

    def test_successful_checkout_creates_order_and_reduces_stock(self):
        response = self.client.post(
            self.checkout_url,
            self.checkout_data
        )

        self.assertEqual(response.status_code, 302)

        order = Order.objects.get(user=self.user)

        self.assertEqual(order.total_amount, Decimal("998.00"))
        self.assertEqual(order.items.count(), 1)

        item = order.items.get()
        self.assertEqual(item.product, self.product)
        self.assertEqual(item.product_name, self.product.name)
        self.assertEqual(item.price, Decimal("499.00"))
        self.assertEqual(item.quantity, 2)

        self.product.refresh_from_db()
        self.assertEqual(self.product.stock, 3)

        self.assertEqual(self.client.session["cart"], {})

    def test_checkout_rejects_quantity_greater_than_stock(self):
        session = self.client.session
        session["cart"] = {str(self.product.pk): 6}
        session.save()

        response = self.client.post(
            self.checkout_url,
            self.checkout_data
        )

        self.assertRedirects(response, reverse("store:cart"))
        self.assertEqual(Order.objects.filter(user=self.user).count(), 0)

        self.product.refresh_from_db()
        self.assertEqual(self.product.stock, 5)

        self.assertEqual(
            self.client.session["cart"][str(self.product.pk)],
            6
        )

    def test_checkout_with_empty_cart_redirects_to_cart(self):
        session = self.client.session
        session["cart"] = {}
        session.save()

        response = self.client.post(
            self.checkout_url,
            self.checkout_data
        )

        self.assertRedirects(response, reverse("store:cart"))
        self.assertEqual(Order.objects.filter(user=self.user).count(), 0)

    def test_checkout_rejects_unavailable_product(self):
        self.product.is_available = False
        self.product.save(update_fields=["is_available"])

        response = self.client.post(
            self.checkout_url,
            self.checkout_data
        )

        self.assertRedirects(response, reverse("store:cart"))
        self.assertEqual(Order.objects.filter(user=self.user).count(), 0)

        self.product.refresh_from_db()
        self.assertEqual(self.product.stock, 5)

    def test_duplicate_checkout_does_not_create_second_order(self):
        first_response = self.client.post(
            self.checkout_url,
            self.checkout_data
        )

        self.assertEqual(first_response.status_code, 302)

        first_order = Order.objects.get(user=self.user)
        self.assertEqual(first_order.items.get().quantity, 2)

        second_response = self.client.post(
            self.checkout_url,
            self.checkout_data
        )

        self.assertRedirects(
            second_response,
            reverse(
                "store:order_confirmation",
                args=[first_order.pk]
            )
        )

        self.assertEqual(
            Order.objects.filter(user=self.user).count(),
            1
        )

        self.assertEqual(
            OrderItem.objects.filter(order=first_order).count(),
            1
        )

        self.product.refresh_from_db()
        self.assertEqual(self.product.stock, 3)
        self.assertEqual(self.client.session["cart"], {})

    def test_checkout_uses_latest_product_price(self):
        self.product.price = Decimal("599.00")
        self.product.save(update_fields=["price"])

        response = self.client.post(
            reverse("store:checkout"),
            self.checkout_data
        )

        self.assertEqual(response.status_code, 302)

        order = Order.objects.get(user=self.user)
        order_item = OrderItem.objects.get(order=order)

        self.assertEqual(order.total_amount, Decimal("1198.00"))
        self.assertEqual(order_item.price, Decimal("599.00"))
        self.product.refresh_from_db()
        self.assertEqual(self.product.stock, 3)

    def test_checkout_rejects_reduced_stock(self):
        self.product.stock = 1
        self.product.save(update_fields=["stock"])

        response = self.client.post(
            reverse("store:checkout"),
            self.checkout_data
        )

        self.assertRedirects(response, reverse("store:cart"))
        self.assertEqual(Order.objects.count(), 0)

        self.product.refresh_from_db()
        self.assertEqual(self.product.stock, 1)
        self.assertEqual(
            self.client.session["cart"][str(self.product.id)],
            2
        )

    
    def test_checkout_rejects_deleted_product(self):
        product_id = self.product.id
        self.product.delete()

        response = self.client.post(
            reverse("store:checkout"),
            self.checkout_data
        )

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, reverse("store:cart"))
        self.assertEqual(Order.objects.count(), 0)

        self.assertIn(
            str(product_id),
            self.client.session["cart"]
        )


class OrderAccessTests(TestCase):

    def setUp(self):
        self.owner = User.objects.create_user(
            username="order_owner",
            password="TestPassword123!"
        )

        self.other_user = User.objects.create_user(
            username="other_customer",
            password="TestPassword123!"
        )

        self.order = Order.objects.create(
            user=self.owner,
            full_name="Order Owner",
            email="owner@example.com",
            phone="9876543210",
            address="123 Test Street",
            city="Mumbai",
            state="Maharashtra",
            postal_code="400001",
            total_amount=Decimal("499.00"),
        )

        self.client.force_login(self.other_user)

    def test_other_user_cannot_view_order_detail(self):
        response = self.client.get(
            reverse("store:order_detail", args=[self.order.pk])
        )

        self.assertEqual(response.status_code, 404)

    def test_other_user_cannot_view_order_confirmation(self):
        response = self.client.get(
            reverse("store:order_confirmation", args=[self.order.pk])
        )

        self.assertEqual(response.status_code, 404)


class CheckoutLoginRequiredTests(TestCase):

    def test_checkout_redirects_anonymous_user_to_login(self):
        response = self.client.get(reverse("store:checkout"))

        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("store:login"), response.url)


class InvalidCheckoutTests(TestCase):

    def setUp(self):
        self.user = User.objects.create_user(
            username="invalid_checkout_user",
            password="TestPassword123!"
        )
        self.client.force_login(self.user)

        category = Category.objects.create(
            name="Invalid Checkout Category"
        )

        self.product = Product.objects.create(
            category=category,
            name="Checkout Test Product",
            description="A product used for testing.",
            price=Decimal("499.00"),
            stock=5,
            is_available=True
        )

        session = self.client.session
        session["cart"] = {str(self.product.pk): 2}
        session.save()

    def test_invalid_checkout_does_not_create_order_or_reduce_stock(self):
        response = self.client.post(
            reverse("store:checkout"),
            {
                "full_name": "",
                "email": "not-an-email",
                "phone": "123",
                "address": "",
                "city": "",
                "state": "",
                "postal_code": "12",
            }
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(Order.objects.filter(user=self.user).count(), 0)

        self.product.refresh_from_db()
        self.assertEqual(self.product.stock, 5)

    def test_checkout_rejects_invalid_product_id(self):
        session = self.client.session
        session["cart"] = {"invalid-id": 2}
        session.save()

        response = self.client.post(
            reverse("store:checkout"),
            {
                "checkout_token": str(uuid.uuid4()),
                "full_name": "Test Customer",
                "email": "customer@example.com",
                "phone": "9876543210",
                "address": "123 Test Street",
                "city": "Mumbai",
                "state": "Maharashtra",
                "postal_code": "400001",
            }
        )

        self.assertRedirects(response, reverse("store:cart"))
        self.assertEqual(Order.objects.filter(user=self.user).count(), 0)

        self.product.refresh_from_db()
        self.assertEqual(self.product.stock, 5)

    def test_checkout_rejects_invalid_quantity(self):
        session = self.client.session
        session["cart"] = {str(self.product.pk): "invalid"}
        session.save()

        response = self.client.post(
            reverse("store:checkout"),
            {
                "checkout_token": str(uuid.uuid4()),
                "full_name": "Test Customer",
                "email": "customer@example.com",
                "phone": "9876543210",
                "address": "123 Test Street",
                "city": "Mumbai",
                "state": "Maharashtra",
                "postal_code": "400001",
            }
        )

        self.assertRedirects(response, reverse("store:cart"))
        self.assertEqual(Order.objects.filter(user=self.user).count(), 0)

        self.product.refresh_from_db()
        self.assertEqual(self.product.stock, 5)


class DatabaseConstraintTests(TestCase):

    def setUp(self):
        self.user = User.objects.create_user(
            username="constraint_test_user",
            password="TestPassword123!"
        )

        self.category = Category.objects.create(
            name="Constraint Test Category"
        )

        self.product = Product.objects.create(
            category=self.category,
            name="Constraint Test Product",
            description="Product for database constraint tests.",
            price=Decimal("499.00"),
            stock=5,
            is_available=True
        )

        self.order = Order.objects.create(
            user=self.user,
            full_name="Test Customer",
            email="test@example.com",
            phone="9876543210",
            address="123 Test Street",
            city="Mumbai",
            state="Maharashtra",
            postal_code="400001",
            total_amount=Decimal("499.00")
        )

    def test_product_rejects_negative_price(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Product.objects.create(
                    category=self.category,
                    name="Invalid Product",
                    description="Negative price test.",
                    price=Decimal("-10.00"),
                    stock=5
                )

    def test_order_rejects_negative_total(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Order.objects.create(
                    user=self.user,
                    full_name="Test Customer",
                    email="test@example.com",
                    phone="9876543210",
                    address="123 Test Street",
                    city="Mumbai",
                    state="Maharashtra",
                    postal_code="400001",
                    total_amount=Decimal("-100.00")
                )

    def test_order_item_rejects_negative_price(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                OrderItem.objects.create(
                    order=self.order,
                    product=self.product,
                    product_name=self.product.name,
                    price=Decimal("-10.00"),
                    quantity=1
                )

    def test_order_item_rejects_zero_quantity(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                OrderItem.objects.create(
                    order=self.order,
                    product=self.product,
                    product_name=self.product.name,
                    price=Decimal("499.00"),
                    quantity=0
                )


class LogoutSecurityTests(TestCase):

    def setUp(self):
        self.user = User.objects.create_user(
            username="logout_security_user",
            password="TestPassword123!"
        )

        self.logout_url = reverse("store:logout")

    def test_logout_rejects_get_request(self):
        self.client.force_login(self.user)

        response = self.client.get(self.logout_url)

        self.assertEqual(response.status_code, 405)
        self.assertTrue(
            self.client.session.get("_auth_user_id")
        )

    def test_logout_accepts_post_request(self):
        self.client.force_login(self.user)

        response = self.client.post(self.logout_url)

        self.assertRedirects(response, reverse("store:home"))
        self.assertNotIn(
            "_auth_user_id",
            self.client.session
        )

    def test_anonymous_user_cannot_post_logout(self):
        response = self.client.post(self.logout_url)

        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("store:login"), response.url)


class AuthenticatedPageRedirectTests(TestCase):

    def setUp(self):
        self.user = User.objects.create_user(
            username="authenticated_page_user",
            password="TestPassword123!"
        )

    def test_logged_in_user_cannot_access_login_page(self):
        self.client.force_login(self.user)

        response = self.client.get(reverse("store:login"))

        self.assertRedirects(
            response,
            reverse("store:home")
        )

    def test_logged_in_user_cannot_access_register_page(self):
        self.client.force_login(self.user)

        response = self.client.get(reverse("store:register"))

        self.assertRedirects(
            response,
            reverse("store:home")
        )

    def test_logged_out_user_can_access_login_page(self):
        response = self.client.get(reverse("store:login"))

        self.assertEqual(response.status_code, 200)

    def test_logged_out_user_can_access_register_page(self):
        response = self.client.get(reverse("store:register"))

        self.assertEqual(response.status_code, 200)
