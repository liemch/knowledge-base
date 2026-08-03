import 'package:flutter_bloc/flutter_bloc.dart';

class AuthBloc extends Bloc<AuthEvent, AuthState> {
  AuthBloc() : super(AuthInitial());
}

class UserCubit extends Cubit<UserState> {
  UserCubit() : super(UserInitial());
}
