package main

import (
	"net/http"

	"github.com/go-chi/chi/v5"
)

func main() {
	r := chi.NewRouter()

	r.Get("/products", listProducts)
	r.Post("/products", createProduct)
	r.Get("/products/{id}", getProduct)
	r.Put("/products/{id}", updateProduct)
	r.Delete("/products/{id}", deleteProduct)

	http.ListenAndServe(":8080", r)
}

func listProducts(w http.ResponseWriter, r *http.Request)     {}
func createProduct(w http.ResponseWriter, r *http.Request)    {}
func getProduct(w http.ResponseWriter, r *http.Request)       {}
func updateProduct(w http.ResponseWriter, r *http.Request)    {}
func deleteProduct(w http.ResponseWriter, r *http.Request)    {}
