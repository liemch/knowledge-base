import { Injectable } from '@angular/core';

@Injectable({ providedIn: 'root' })
export class ProductsService {
  private basePath = '/products/api/v1';

  getAll() {
    return this.baseApiService.get(`${this.basePath}/items`);
  }

  create(data: any) {
    return this.baseApiService.post(`${this.basePath}/items`, data);
  }
}
