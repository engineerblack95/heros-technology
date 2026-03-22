// M:\eshop\eshop\static\js\cart.js

// Navbar scroll effect
window.addEventListener('scroll', function () {
  const navbar = document.querySelector('.navbar');
  navbar.classList.toggle('scrolled', window.scrollY > 20);
});

// Auto-dismiss alerts after 5 seconds
setTimeout(function() {
  const alerts = document.querySelectorAll('.alert');
  alerts.forEach(function(alert) {
    const bsAlert = new bootstrap.Alert(alert);
    bsAlert.close();
  });
}, 5000);

// =========================================
// AJAX Cart Functionality
// =========================================

document.addEventListener('DOMContentLoaded', function() {
  
  // Get CSRF token from cookie
  function getCookie(name) {
    let cookieValue = null;
    if (document.cookie && document.cookie !== '') {
      const cookies = document.cookie.split(';');
      for (let i = 0; i < cookies.length; i++) {
        const cookie = cookies[i].trim();
        if (cookie.substring(0, name.length + 1) === (name + '=')) {
          cookieValue = decodeURIComponent(cookie.substring(name.length + 1));
          break;
        }
      }
    }
    return cookieValue;
  }
  
  const csrftoken = getCookie('csrftoken');
  
  // Function to update cart count in navbar
  function updateCartCount() {
    const apiUrl = '/cart/api/count/';  // Hardcoded URL to avoid template tags
    
    fetch(apiUrl)
      .then(response => {
        if (!response.ok) {
          throw new Error('Network response was not ok');
        }
        return response.json();
      })
      .then(data => {
        const cartBadge = document.getElementById('cart-count-badge');
        if (cartBadge) {
          if (data.count > 0) {
            cartBadge.textContent = data.count;
            cartBadge.style.display = 'flex';
          } else {
            cartBadge.style.display = 'none';
          }
        }
      })
      .catch(error => console.error('Error updating cart count:', error));
  }
  
  // Notification function
  function showNotification(message, type) {
    // Remove any existing notifications
    const existingNotifications = document.querySelectorAll('.cart-notification');
    existingNotifications.forEach(n => n.remove());
    
    // Create notification element
    const notification = document.createElement('div');
    notification.className = `cart-notification alert alert-${type} alert-dismissible fade show`;
    notification.setAttribute('role', 'alert');
    notification.style.zIndex = '9999';
    notification.innerHTML = `
      <div class="d-flex align-items-center">
        ${type === 'success' ? '<i class="bi bi-check-circle-fill me-2 fs-5"></i>' : '<i class="bi bi-exclamation-triangle-fill me-2 fs-5"></i>'}
        <div class="flex-grow-1">${message}</div>
        <button type="button" class="btn-close ms-2" data-bs-dismiss="alert" aria-label="Close"></button>
      </div>
    `;
    
    document.body.appendChild(notification);
    
    // Auto remove after 3 seconds
    setTimeout(() => {
      if (notification) {
        notification.style.transition = 'opacity 0.3s';
        notification.style.opacity = '0';
        setTimeout(() => notification.remove(), 300);
      }
    }, 3000);
  }
  
  // Initial cart count update
  updateCartCount();
  
  // Handle all add to cart forms
  document.querySelectorAll('.add-to-cart-form').forEach(form => {
    form.addEventListener('submit', function(e) {
      e.preventDefault();
      
      const productId = this.dataset.productId;
      const quantityInput = this.querySelector('input[name="quantity"]');
      const quantity = quantityInput ? quantityInput.value : 1;
      const submitButton = this.querySelector('button[type="submit"]');
      const originalText = submitButton ? submitButton.innerHTML : 'Add to Cart';
      
      // Show loading state
      if (submitButton) {
        submitButton.innerHTML = '<span class="spinner-border spinner-border-sm me-2"></span>Adding...';
        submitButton.disabled = true;
      }
      
      fetch('/cart/api/update/', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'X-CSRFToken': csrftoken
        },
        body: JSON.stringify({
          action: 'add',
          product_id: parseInt(productId),
          quantity: parseInt(quantity)
        })
      })
      .then(response => response.json())
      .then(data => {
        if (data.success) {
          // Show success message
          showNotification(data.message, 'success');
          // Update cart count
          updateCartCount();
          
          // Update available stock display if exists
          const stockElement = document.querySelector('.available-stock');
          if (stockElement && stockElement.dataset.stock) {
            const newStock = parseInt(stockElement.dataset.stock) - parseInt(quantity);
            if (newStock >= 0) {
              stockElement.textContent = newStock;
              stockElement.dataset.stock = newStock;
              
              // Update max attribute of quantity input
              if (quantityInput) {
                quantityInput.max = newStock;
              }
            }
          }
        } else {
          showNotification(data.error, 'danger');
        }
      })
      .catch(error => {
        console.error('Error:', error);
        showNotification('An error occurred', 'danger');
      })
      .finally(() => {
        // Restore button
        if (submitButton) {
          submitButton.innerHTML = originalText;
          submitButton.disabled = false;
        }
      });
    });
  });
  
  // Handle cart page forms (update, remove, clear)
  if (document.querySelector('.cart-page')) {
    
    // Update quantity forms
    document.querySelectorAll('.update-cart-form').forEach(form => {
      form.addEventListener('submit', function(e) {
        e.preventDefault();
        
        const itemId = this.dataset.itemId;
        const quantityInput = this.querySelector('input[name="quantity"]');
        const quantity = quantityInput ? quantityInput.value : 1;
        
        fetch('/cart/api/update/', {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
            'X-CSRFToken': csrftoken
          },
          body: JSON.stringify({
            action: 'update',
            item_id: parseInt(itemId),
            quantity: parseInt(quantity)
          })
        })
        .then(response => response.json())
        .then(data => {
          if (data.success) {
            showNotification(data.message, 'success');
            updateCartCount();
            // Reload page after short delay to show updated totals
            setTimeout(() => location.reload(), 1000);
          } else {
            showNotification(data.error, 'danger');
          }
        })
        .catch(error => {
          console.error('Error:', error);
          showNotification('An error occurred', 'danger');
        });
      });
    });
    
    // Remove item forms
    document.querySelectorAll('.remove-item-form').forEach(form => {
      form.addEventListener('submit', function(e) {
        e.preventDefault();
        
        if (!confirm('Remove this item from cart?')) return;
        
        const itemId = this.dataset.itemId;
        const row = this.closest('.cart-row');
        
        fetch('/cart/api/update/', {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
            'X-CSRFToken': csrftoken
          },
          body: JSON.stringify({
            action: 'remove',
            item_id: parseInt(itemId)
          })
        })
        .then(response => response.json())
        .then(data => {
          if (data.success) {
            showNotification(data.message, 'success');
            // Remove row with animation
            if (row) {
              row.style.transition = 'opacity 0.3s';
              row.style.opacity = '0';
              setTimeout(() => {
                row.remove();
                updateCartCount();
                // Check if cart is empty
                if (document.querySelectorAll('.cart-row').length === 0) {
                  location.reload();
                }
              }, 300);
            }
          } else {
            showNotification(data.error, 'danger');
          }
        })
        .catch(error => {
          console.error('Error:', error);
          showNotification('An error occurred', 'danger');
        });
      });
    });
    
    // Clear cart form
    const clearCartForm = document.querySelector('.clear-cart-form');
    if (clearCartForm) {
      clearCartForm.addEventListener('submit', function(e) {
        e.preventDefault();
        
        if (!confirm('Clear your entire cart?')) return;
        
        fetch('/cart/api/update/', {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
            'X-CSRFToken': csrftoken
          },
          body: JSON.stringify({
            action: 'clear'
          })
        })
        .then(response => response.json())
        .then(data => {
          if (data.success) {
            showNotification(data.message, 'success');
            updateCartCount();
            // Reload to show empty cart
            setTimeout(() => location.reload(), 1000);
          } else {
            showNotification(data.error, 'danger');
          }
        })
        .catch(error => {
          console.error('Error:', error);
          showNotification('An error occurred', 'danger');
        });
      });
    }
  }
  
  // Update cart count every 30 seconds
  setInterval(updateCartCount, 30000);
});